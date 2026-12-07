"""
agents/farmer_advisory_agent.py — Bilingual (Hindi + English) Agricultural RAG Assistant.

Implements:
- Document ingestion from curated ICAR / RPCAU Pusa / BAU Sabour / DPPQS JSON + dynamic DB docs
- Recursive overlap document chunking preserving verified source metadata
- Vector similarity search powered by **FAISS** (`faiss.IndexFlatIP` cosine similarity on L2-normalized vectors)
- Dual embedding backend:
  1. Multilingual HuggingFace embeddings (`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`)
     when `USE_HF_EMBEDDINGS=true` and package/cache is available.
  2. Bilingual Devanagari + Hinglish + English TF-IDF word+char vector embeddings (offline-safe default)
     with domain-specific Hindi/Hinglish/English crop-disease synonym expansion.
- Optional LLM response generation via OpenAI-compatible API (`OPENAI_API_KEY`) using strict
  safety prompting, OR strictly grounded extractive RAG response mode when no LLM key is set.
- Safety rules:
  * NEVER hallucinates chemical pesticide dosages/concentrations.
  * Detects vague queries lacking crop/symptom context and asks targeted follow-up questions.
  * Returns verified ICAR / SAU / GoI source citations with every reply.
"""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import math
from collections import Counter

import httpx
import numpy as np

try:
    from sklearn.feature_extraction.text import TfidfVectorizer

    HAS_SKLEARN = True
except ImportError:
    TfidfVectorizer = None  # type: ignore[assignment]
    HAS_SKLEARN = False


class _LiteTfidfVectorizer:
    """Lightweight pure-NumPy TF-IDF vectorizer fallback when scikit-learn is omitted."""

    _WORD_RE = re.compile(r"\b\w+\b", flags=re.UNICODE)

    def __init__(
        self,
        analyzer: str = "word",
        ngram_range: Tuple[int, int] = (1, 1),
        max_features: int = 4000,
    ) -> None:
        self.analyzer = analyzer
        self.ngram_range = ngram_range
        self.max_features = max_features
        self.vocab_: Dict[str, int] = {}
        self.idf_: np.ndarray = np.array([], dtype=np.float32)

    def _tokenize(self, text: str) -> List[str]:
        low = text.lower()
        lo, hi = self.ngram_range
        if self.analyzer == "char_wb":
            tokens: List[str] = []
            for word in self._WORD_RE.findall(low):
                padded = f" {word} "
                wlen = len(padded)
                for n in range(lo, hi + 1):
                    if wlen >= n:
                        tokens.extend(padded[i : i + n] for i in range(wlen - n + 1))
            return tokens
        words = self._WORD_RE.findall(low)
        out: List[str] = []
        wlen = len(words)
        for n in range(lo, hi + 1):
            if n == 1:
                out.extend(words)
            elif wlen >= n:
                out.extend(" ".join(words[i : i + n]) for i in range(wlen - n + 1))
        return out

    def fit_transform(self, texts: List[str]) -> np.ndarray:
        doc_counts: List[Counter[str]] = [Counter(self._tokenize(t)) for t in texts]
        total_tf: Counter[str] = Counter()
        df: Counter[str] = Counter()
        for cnt in doc_counts:
            total_tf.update(cnt)
            for term in cnt:
                df[term] += 1
        top_terms = [term for term, _ in total_tf.most_common(self.max_features)]
        self.vocab_ = {term: idx for idx, term in enumerate(top_terms)}
        n_docs = len(texts)
        self.idf_ = np.array(
            [math.log((1.0 + n_docs) / (1.0 + df[t])) + 1.0 for t in top_terms],
            dtype=np.float32,
        )
        return self._build_matrix(doc_counts)

    def transform(self, texts: List[str]) -> np.ndarray:
        doc_counts = [Counter(self._tokenize(t)) for t in texts]
        return self._build_matrix(doc_counts)

    def _build_matrix(self, doc_counts: List[Counter[str]]) -> np.ndarray:
        mat = np.zeros((len(doc_counts), max(1, len(self.vocab_))), dtype=np.float32)
        if not self.vocab_:
            return mat
        for row_idx, cnt in enumerate(doc_counts):
            for term, freq in cnt.items():
                col = self.vocab_.get(term)
                if col is not None:
                    mat[row_idx, col] = (1.0 + math.log(freq)) * self.idf_[col]
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        return np.divide(mat, np.maximum(norms, 1e-12)).astype(np.float32)

try:
    import faiss

    HAS_FAISS = True
except ImportError:
    faiss = None  # type: ignore[assignment]
    HAS_FAISS = False

try:
    from langchain_core.documents import Document as LCDocument
    from langchain_core.prompts import PromptTemplate
except ImportError:  # pragma: no cover
    LCDocument = None  # type: ignore[assignment]
    PromptTemplate = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

# Cross-lingual agricultural concept expansion (bridges Hindi Devanagari, Hinglish, and English queries)
BILINGUAL_SYNONYMS: Dict[str, List[str]] = {
    "आलू": ["potato", "aalu", "alu"],
    "aalu": ["potato", "आलू"],
    "alu": ["potato", "आलू"],
    "potato": ["आलू", "aalu"],
    "टमाटर": ["tomato", "tamatar"],
    "tamatar": ["tomato", "टमाटर"],
    "tomato": ["टमाटर", "tamatar"],
    "धान": ["rice", "paddy", "dhan"],
    "dhan": ["rice", "paddy", "धान"],
    "rice": ["धान", "dhan", "paddy"],
    "paddy": ["धान", "rice", "dhan"],
    "गेहूँ": ["wheat", "gehun", "gehu"],
    "गेहूं": ["wheat", "gehun", "gehu", "गेहूँ"],
    "gehun": ["wheat", "गेहूँ"],
    "gehu": ["wheat", "गेहूँ"],
    "wheat": ["गेहूँ", "gehun"],
    "मक्का": ["maize", "corn", "makka"],
    "makka": ["maize", "corn", "मक्का"],
    "maize": ["मक्का", "corn", "makka"],
    "लीची": ["litchi", "lychee", "muzaffarpur"],
    "litchi": ["लीची", "muzaffarpur"],
    "पछेती": ["late", "blight", "pacheti", "phytophthora"],
    "pacheti": ["late", "blight", "पछेती"],
    "अगेती": ["early", "blight", "ageti", "alternaria"],
    "ageti": ["early", "blight", "अगेती"],
    "झुलसा": ["blight", "jhulsa"],
    "jhulsa": ["blight", "झुलसा"],
    "झोंका": ["blast", "jhonka", "magnaporthe"],
    "ब्लास्ट": ["blast", "jhonka", "झोंका"],
    "jhonka": ["blast", "झोंका"],
    "blast": ["झोंका", "ब्लास्ट", "jhonka"],
    "रतुआ": ["rust", "ratua", "puccinia"],
    "ratua": ["rust", "रतुआ"],
    "rust": ["रतुआ", "गेरुई", "ratua"],
    "पीला": ["yellow", "pila", "chlorosis"],
    "pila": ["yellow", "पीला"],
    "जीवाणु": ["bacterial", "blb", "xanthomonas", "jiwanu"],
    "मरोड़िया": ["curl", "virus", "tolcv", "whitefly", "पर्ण"],
    "marodiya": ["curl", "virus", "मरोड़िया"],
    "कुंचन": ["curl", "virus", "मरोड़िया"],
    "मक्खी": ["whitefly", "safed", "virus"],
    "दवाई": ["pesticide", "fungicide", "spray", "safety", "dosage"],
    "दवा": ["pesticide", "fungicide", "spray", "safety", "dosage"],
    "मात्रा": ["dosage", "dose", "safety", "label", "kvk"],
    "dosage": ["मात्रा", "dose", "safety", "label", "pesticide"],
    "dose": ["मात्रा", "dosage", "safety", "label", "pesticide"],
    "pesticide": ["दवाई", "कीटनाशक", "safety", "dppqs"],
    "कीटनाशक": ["pesticide", "safety", "ipm", "dppqs"],
    "हेल्पलाइन": ["helpline", "kvk", "1800", "rpcau", "bau"],
    "केवीके": ["kvk", "helpline", "patna", "bihar"],
    "kvk": ["केवीके", "helpline", "rpcau", "bau"],
    "स्वस्थ": ["healthy", "prevention", "soil"],
    "मिट्टी": ["soil", "fertilizer", "healthy"],
}

DOSAGE_QUERY_TERMS = {
    "dose", "dosage", "ml", "gram", "gm", "litre", "liter", "quantity", "how much spray",
    "मात्रा", "कितना डालें", "कितनी दवा", "kitna", "kitni dawai", "dawai ki matra", "ml/l",
}

VAGUE_PATTERNS = [
    r"^(hi|hello|namaste|नमस्ते|प्रणाम|help|मदद)[\s!.?]*$",
    r"(meri|my|हमारी|मेरी)\s+(fasal|crop|पौधा|फसल)\s+(kharab|sick|bad|खराब|सूख)",
]

KNOWN_CROP_TOKENS = {
    "potato", "aalu", "alu", "आलू",
    "tomato", "tamatar", "टमाटर",
    "rice", "paddy", "dhan", "धान",
    "wheat", "gehun", "gehu", "गेहूँ", "गेहूं",
    "maize", "corn", "makka", "मक्का",
    "litchi", "lychee", "लीची",
    "mango", "aam", "आम",
    "lentil", "masoor", "मसूर",
}

GENERAL_TOPIC_TOKENS = {
    "kvk", "केवीके", "helpline", "हेल्पलाइन", "pesticide", "कीटनाशक", "safety", "सुरक्षा",
    "soil", "मिट्टी", "photo", "फ़ोटो", "camera", "healthy", "स्वस्थ", "dosage", "मात्रा",
    "blight", "झुलसा", "blast", "झोंका", "ब्लास्ट", "rust", "रतुआ", "curl", "मरोड़िया",
    "whitefly", "मक्खी", "fungicide", "फफूंदनाशी", "dawai", "दवा", "दवाई", "spray", "छिड़काव",
    "rpcau", "bau", "icar", "patna", "nalanda", "muzaffarpur", "bihar", "बिहार",
}

SYSTEM_PROMPT_TEMPLATE = """You are AI Crop Doctor, a trusted bilingual agricultural advisory assistant helping small farmers in Bihar, India.
Use ONLY the verified ICAR / agricultural university / government context provided below.

STRICT SAFETY RULES:
1. Respond in {target_language} in simple, warm, farmer-friendly language.
2. NEVER invent or guess chemical pesticide/fungicide dosages, concentrations (e.g., ml/L or g/acre), or unverified spray recipes. Direct farmers to the official CIBRC product label and their local Krishi Vigyan Kendra (KVK) or Kisan Call Centre (1800-180-1551) for exact dosage.
3. Explicitly note that AI advice is preliminary support, NOT a confirmed laboratory diagnosis.
4. Structure clearly with: Probable Issue, Key Symptoms, Safe Organic/Cultural Management, Prevention, and Verified Source.
5. If crop or district details are missing and essential, politely ask a short follow-up question.

Verified Context:
{context}

Farmer Context: Crop={crop_hint}, District={district}, Bihar
Question: {question}
"""


def detect_language(text: str, preferred: Optional[str] = None) -> str:
    """Detect whether to answer in Hindi (`'hi'`) or English (`'en'`)."""
    if preferred:
        pref = preferred.strip().lower()
        if pref in {"hi", "hindi", "हिन्दी", "हिंदी"}:
            return "hi"
        if pref in {"en", "english"}:
            return "en"
    # Devanagari Unicode block: U+0900..U+097F
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    hinglish_markers = {"meri", "fasal", "kheti", "dawai", "patte", "patti", "rog", "upay", "kaise", "aalu", "dhan", "gehun"}
    tokens = set(re.findall(r"[a-zA-Z]+", text.lower()))
    if len(tokens & hinglish_markers) >= 2:
        return "hi"
    return "en"


def expand_bilingual_query(text: str) -> str:
    """Augment query with cross-lingual domain equivalents for high-recall Hindi/English retrieval."""
    lowered = text.lower()
    extras: List[str] = []
    for token, syns in BILINGUAL_SYNONYMS.items():
        if token in lowered:
            extras.extend(syns)
    if not extras:
        return text
    return f"{text} " + " ".join(sorted(set(extras)))


def chunk_text(text: str, chunk_size: int = 550, overlap: int = 90) -> List[str]:
    """Split document text cleanly at sentence boundaries with configurable character overlap."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) <= chunk_size:
        return [cleaned] if cleaned else []

    sentences = re.split(r"(?<=[.।?!])\s+", cleaned)
    chunks: List[str] = []
    current = ""

    for sent in sentences:
        if len(current) + len(sent) + 1 <= chunk_size:
            current = f"{current} {sent}".strip()
        else:
            if current:
                chunks.append(current)
                tail = current[-overlap:].strip() if overlap > 0 else ""
                current = f"{tail} {sent}".strip()
            else:
                # Very long single sentence fallback
                for i in range(0, len(sent), max(1, chunk_size - overlap)):
                    chunks.append(sent[i : i + chunk_size].strip())
                current = ""
    if current:
        chunks.append(current)
    return chunks


@dataclass
class KBChunk:
    chunk_id: str
    doc_id: str
    crop: str
    crop_hi: str
    disease_key: str
    title_en: str
    title_hi: str
    source: str
    source_url: str
    source_type: str
    region: str
    text_index: str
    text_en: str
    text_hi: str
    keywords: List[str] = field(default_factory=list)


class FarmerAdvisoryAgent:
    """Bilingual agricultural RAG assistant backed by FAISS vector similarity search."""

    def __init__(
        self,
        knowledge_base_path: str | Path = "data/knowledge_base/bihar_icar_knowledge.json",
        use_hf_embeddings: Optional[bool] = None,
        embedding_model_name: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        chunk_size: int = 580,
        chunk_overlap: int = 80,
    ) -> None:
        self.kb_path = Path(knowledge_base_path)
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.embedding_model_name = embedding_model_name
        env_hf = os.getenv("USE_HF_EMBEDDINGS", "false").lower() == "true"
        self.use_hf_embeddings = env_hf if use_hf_embeddings is None else use_hf_embeddings

        self.openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
        self.openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
        self.openai_base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")

        self.prompt = (
            PromptTemplate(
                input_variables=["target_language", "context", "crop_hint", "district", "question"],
                template=SYSTEM_PROMPT_TEMPLATE,
            )
            if PromptTemplate is not None
            else None
        )

        self.documents: List[Dict[str, Any]] = []
        self.chunks: List[KBChunk] = []
        self.embedding_backend = "tfidf_faiss" if HAS_FAISS else "tfidf_numpy"
        self.hf_model: Any = None
        self.word_vectorizer: Any = None
        self.char_vectorizer: Any = None
        self.faiss_index: Any = None
        self.matrix: Optional[np.ndarray] = None

        if self.use_hf_embeddings:
            self._try_load_hf_embedder()

        if self.kb_path.exists():
            raw_docs = json.loads(self.kb_path.read_text(encoding="utf-8"))
            self.ingest_documents(raw_docs)

    def _try_load_hf_embedder(self) -> None:
        try:
            from sentence_transformers import SentenceTransformer

            self.hf_model = SentenceTransformer(self.embedding_model_name)
            self.embedding_backend = "hf_multilingual_faiss" if HAS_FAISS else "hf_multilingual_numpy"
            logger.info("Loaded multilingual SentenceTransformer: %s", self.embedding_model_name)
        except Exception as exc:
            logger.warning("Could not load HuggingFace embeddings (%s); using offline bilingual TF-IDF + FAISS.", exc)
            self.hf_model = None

    def get_status(self) -> Dict[str, Any]:
        return {
            "documents_indexed": len(self.documents),
            "chunks_indexed": len(self.chunks),
            "vector_backend": "faiss" if (HAS_FAISS and self.faiss_index is not None) else "numpy_cosine",
            "embedding_backend": self.embedding_backend,
            "llm_mode": f"openai:{self.openai_model}" if self.openai_api_key else "verified_local_rag",
            "faiss_available": HAS_FAISS,
        }

    def ingest_documents(self, docs: List[Dict[str, Any]]) -> int:
        """Replace corpus with given structured agricultural documents, chunk them, and rebuild FAISS index."""
        self.documents = list(docs)
        self.chunks = []

        for doc in self.documents:
            doc_id = str(doc.get("doc_id") or doc.get("doc_key") or f"doc-{len(self.chunks)}")
            title_en = doc.get("title") or doc.get("title_en") or doc_id
            title_hi = doc.get("title_hi") or title_en
            crop = doc.get("crop") or "General"
            crop_hi = doc.get("crop_hi") or crop
            disease_key = doc.get("disease_key") or ""
            source = doc.get("source") or "ICAR / Government Publication"
            source_url = doc.get("source_url") or ""
            source_type = doc.get("source_type") or "Verified Agricultural Source"
            region = doc.get("region") or "Bihar"
            keywords = doc.get("keywords") or []
            if isinstance(keywords, str):
                try:
                    keywords = json.loads(keywords)
                except json.JSONDecodeError:
                    keywords = [k.strip() for k in keywords.split(",") if k.strip()]

            content_en = doc.get("content_en") or doc.get("content") or ""
            content_hi = doc.get("content_hi") or content_en

            en_chunks = chunk_text(content_en, self.chunk_size, self.chunk_overlap) or [content_en]
            hi_chunks = chunk_text(content_hi, self.chunk_size, self.chunk_overlap) or [content_hi]
            n_chunks = max(len(en_chunks), len(hi_chunks))

            kw_str = " ".join(str(k) for k in keywords)
            for idx in range(n_chunks):
                ce = en_chunks[min(idx, len(en_chunks) - 1)]
                ch = hi_chunks[min(idx, len(hi_chunks) - 1)]
                index_blob = expand_bilingual_query(
                    f"{title_en} {title_hi} {crop} {crop_hi} {disease_key.replace('___', ' ')} {kw_str} {source} {ce} {ch}"
                )
                self.chunks.append(
                    KBChunk(
                        chunk_id=f"{doc_id}::chunk-{idx}",
                        doc_id=doc_id,
                        crop=crop,
                        crop_hi=crop_hi,
                        disease_key=disease_key,
                        title_en=title_en,
                        title_hi=title_hi,
                        source=source,
                        source_url=source_url,
                        source_type=source_type,
                        region=region,
                        text_index=index_blob,
                        text_en=ce,
                        text_hi=ch,
                        keywords=[str(k).lower() for k in keywords],
                    )
                )

        self._rebuild_index()
        return len(self.chunks)

    def add_knowledge(self, document: Dict[str, Any]) -> int:
        """Add or update a single verified agricultural document and re-index vectors."""
        new_id = str(document.get("doc_id") or document.get("doc_key") or f"custom-{len(self.documents)+1}")
        filtered = [d for d in self.documents if str(d.get("doc_id") or d.get("doc_key")) != new_id]
        doc_copy = dict(document)
        doc_copy["doc_id"] = new_id
        filtered.append(doc_copy)
        return self.ingest_documents(filtered)

    def _rebuild_index(self) -> None:
        if not self.chunks:
            self.faiss_index = None
            self.matrix = None
            return

        corpus = [c.text_index for c in self.chunks]
        vectors = self._embed_corpus(corpus)
        # L2-normalize so inner product == cosine similarity
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        vectors = np.divide(vectors, np.maximum(norms, 1e-12)).astype(np.float32)
        self.matrix = np.ascontiguousarray(vectors)

        if HAS_FAISS:
            index = faiss.IndexFlatIP(self.matrix.shape[1])
            index.add(self.matrix)
            self.faiss_index = index
        else:
            self.faiss_index = None

    def _embed_corpus(self, texts: List[str]) -> np.ndarray:
        if self.hf_model is not None:
            return np.asarray(self.hf_model.encode(texts, show_progress_bar=False), dtype=np.float32)

        if HAS_SKLEARN and TfidfVectorizer is not None:
            self.word_vectorizer = TfidfVectorizer(
                lowercase=True,
                ngram_range=(1, 2),
                token_pattern=r"(?u)\b\w+\b",
                sublinear_tf=True,
                max_features=4000,
            )
            self.char_vectorizer = TfidfVectorizer(
                lowercase=True,
                analyzer="char_wb",
                ngram_range=(3, 5),
                sublinear_tf=True,
                max_features=4000,
            )
            w_mat = self.word_vectorizer.fit_transform(texts).toarray().astype(np.float32)
            c_mat = self.char_vectorizer.fit_transform(texts).toarray().astype(np.float32)
        else:
            self.word_vectorizer = _LiteTfidfVectorizer(analyzer="word", ngram_range=(1, 2), max_features=4000)
            self.char_vectorizer = _LiteTfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=4000)
            w_mat = self.word_vectorizer.fit_transform(texts)
            c_mat = self.char_vectorizer.fit_transform(texts)
        return np.hstack([w_mat * 1.35, c_mat * 0.65]).astype(np.float32)

    def _embed_query(self, query_text: str) -> np.ndarray:
        if self.hf_model is not None:
            vec = np.asarray(self.hf_model.encode([query_text], show_progress_bar=False), dtype=np.float32)
        else:
            assert self.word_vectorizer is not None and self.char_vectorizer is not None
            w_raw = self.word_vectorizer.transform([query_text])
            c_raw = self.char_vectorizer.transform([query_text])
            w_vec = w_raw.toarray().astype(np.float32) if hasattr(w_raw, "toarray") else np.asarray(w_raw, dtype=np.float32)
            c_vec = c_raw.toarray().astype(np.float32) if hasattr(c_raw, "toarray") else np.asarray(c_raw, dtype=np.float32)
            vec = np.hstack([w_vec * 1.35, c_vec * 0.65]).astype(np.float32)

        norm = np.linalg.norm(vec, axis=1, keepdims=True)
        return np.ascontiguousarray(np.divide(vec, np.maximum(norm, 1e-12)).astype(np.float32))

    def retrieve(
        self,
        question: str,
        top_k: int = 3,
        crop_hint: Optional[str] = None,
        disease_key: Optional[str] = None,
    ) -> List[Tuple[KBChunk, float]]:
        """Retrieve top-k verified document chunks deduplicated by source document."""
        if not self.chunks or self.matrix is None:
            return []

        parts = [question]
        if crop_hint and crop_hint.lower() not in {"auto", "unknown", "all", ""}:
            parts.append(crop_hint)
        if disease_key:
            parts.append(disease_key.replace("___", " ").replace("_", " "))

        expanded = expand_bilingual_query(" ".join(parts))
        q_vec = self._embed_query(expanded)

        fetch_k = min(len(self.chunks), max(top_k * 4, 12))
        if HAS_FAISS and self.faiss_index is not None:
            scores, indices = self.faiss_index.search(q_vec, fetch_k)
            raw_pairs = list(zip(indices[0].tolist(), scores[0].tolist()))
        else:
            sims = (self.matrix @ q_vec[0]).tolist()
            raw_pairs = sorted(enumerate(sims), key=lambda kv: kv[1], reverse=True)[:fetch_k]

        # Re-rank with gentle metadata boost for exact disease_key / crop match
        q_lower = expanded.lower()
        crop_lower = (crop_hint or "").strip().lower()
        best_by_doc: Dict[str, Tuple[KBChunk, float]] = {}

        for idx, base_score in raw_pairs:
            if idx < 0 or idx >= len(self.chunks):
                continue
            chunk = self.chunks[idx]
            score = float(base_score)
            if disease_key and chunk.disease_key.lower() == disease_key.lower():
                score += 0.45
            if crop_lower and crop_lower not in {"auto", "unknown", ""}:
                if chunk.crop.lower() == crop_lower or chunk.crop_hi.lower() == crop_lower:
                    score += 0.14
            # Keyword direct hit boost
            kw_hits = sum(1 for kw in chunk.keywords if kw and kw in q_lower)
            score += min(0.24, kw_hits * 0.05)

            prev = best_by_doc.get(chunk.doc_id)
            if prev is None or score > prev[1]:
                best_by_doc[chunk.doc_id] = (chunk, score)

        ranked = sorted(best_by_doc.values(), key=lambda x: x[1], reverse=True)
        return ranked[:top_k]

    def _dynamic_domain_tokens(self) -> set[str]:
        tokens = set(KNOWN_CROP_TOKENS) | set(GENERAL_TOPIC_TOKENS)
        for doc in self.documents:
            for field_name in ("crop", "crop_hi"):
                val = str(doc.get(field_name) or "").strip().lower()
                if val and val not in {"general", "सामान्य"}:
                    tokens.add(val)
            kws = doc.get("keywords") or []
            if isinstance(kws, list):
                for kw in kws:
                    kw_s = str(kw).strip().lower()
                    if len(kw_s) >= 3:
                        tokens.add(kw_s)
        return tokens

    def _needs_clarification(self, question: str, crop_hint: Optional[str]) -> bool:
        q = question.strip().lower()
        if len(q) < 6:
            return True
        domain_tokens = self._dynamic_domain_tokens()
        has_crop_hint = bool(crop_hint and crop_hint.lower() not in {"auto", "unknown", ""})
        has_domain_token = has_crop_hint or any(tok in q for tok in domain_tokens)
        for pattern in VAGUE_PATTERNS:
            if re.search(pattern, q) and not has_domain_token:
                return True
        if not has_domain_token and len(q.split()) <= 7:
            return True
        return False

    def _is_dosage_question(self, question: str) -> bool:
        ql = question.lower()
        return any(term in ql for term in DOSAGE_QUERY_TERMS)

    def _get_full_doc(self, doc_id: str) -> Optional[Dict[str, Any]]:
        for doc in self.documents:
            if str(doc.get("doc_id") or doc.get("doc_key")) == doc_id:
                return doc
        return None

    def query(
        self,
        question: str,
        language: Optional[str] = None,
        crop_hint: Optional[str] = None,
        district: Optional[str] = None,
        disease_key: Optional[str] = None,
        top_k: int = 3,
    ) -> Dict[str, Any]:
        """Answer a farmer question using grounded RAG retrieval and optional LLM synthesis."""
        cleaned_q = question.strip()
        if not cleaned_q:
            raise ValueError("Question cannot be empty.")

        lang = detect_language(cleaned_q, preferred=language)
        district_label = district or ("बिहार (जिला नहीं बताया गया)" if lang == "hi" else "Bihar (district not specified)")

        # Ask for missing crop/location details when question is too vague
        if not disease_key and self._needs_clarification(cleaned_q, crop_hint):
            answer = (
                "नमस्ते किसान भाई/बहन! सटीक और सुरक्षित कृषि सलाह देने के लिए कृपया यह जानकारी साझा करें:\n"
                "1. **फसल का नाम** (जैसे धान, गेहूँ, आलू, टमाटर, मक्का या लीची)\n"
                "2. **बिहार का जिला** (जैसे पटना, नालंदा, मुजफ्फरपुर, भागलपुर, गया, पूर्णिया)\n"
                "3. **दिखने वाले लक्षण** (धब्बों का रंग, पीलापन, पत्ती मुड़ना, सफेद पाउडर या सूखना)\n\n"
                "आप **'फ़ोटो अपलोड करें'** पेज पर पत्ती की साफ तस्वीर भी भेज सकते हैं। "
                "तत्काल निःशुल्क विशेषज्ञ सहायता हेतु किसान कॉल सेंटर **1800-180-1551** पर कॉल करें।"
                if lang == "hi"
                else "Hello! To give you accurate, verified agricultural guidance, please share:\n"
                "1. **Crop name** (e.g., Rice, Wheat, Potato, Tomato, Maize, or Litchi)\n"
                "2. **Your Bihar district** (e.g., Patna, Nalanda, Muzaffarpur, Bhagalpur, Gaya, Purnia)\n"
                "3. **Visible symptoms** (spot color/shape, yellowing, curling, powdery stripes, or wilting)\n\n"
                "You can also upload a close-up leaf photo on the **Upload** page. "
                "For immediate toll-free expert help, call Kisan Call Centre at **1800-180-1551**."
            )
            return {
                "answer": answer,
                "language": lang,
                "confidence": 0.45,
                "needs_clarification": True,
                "dosage_safety_triggered": False,
                "llm_mode": "clarification_prompt",
                "sources": [
                    {
                        "doc_id": "bihar-kvk-directory-helplines",
                        "title": "बिहार KVK व किसान हेल्पलाइन" if lang == "hi" else "Bihar KVK & Farmer Helplines",
                        "source": "ATARI Zone-IV Patna, RPCAU Pusa & BAU Sabour",
                        "source_url": "https://atari-patna.icar.gov.in/",
                        "relevance": 1.0,
                    }
                ],
                "follow_up_questions": (
                    [
                        "आलू में पछेती झुलसा के लक्षण और बचाव क्या हैं?",
                        "धान में झोंका (ब्लास्ट) रोग की रोकथाम कैसे करें?",
                        "गेहूँ में पीला रतुआ की पहचान कैसे करें?",
                    ]
                    if lang == "hi"
                    else [
                        "How to identify and prevent potato late blight?",
                        "What is the safe management for rice leaf blast?",
                        "How to check wheat yellow rust vs nutrient yellowing?",
                    ]
                ),
            }

        retrieved = self.retrieve(cleaned_q, top_k=top_k, crop_hint=crop_hint, disease_key=disease_key)
        is_dosage = self._is_dosage_question(cleaned_q)

        # Ensure pesticide safety doc is included when user asks about dosage/chemicals
        if is_dosage and not any(c.doc_id == "icar-safe-pesticide-stewardship" for c, _ in retrieved):
            safety_doc = self._get_full_doc("icar-safe-pesticide-stewardship")
            if safety_doc:
                safety_chunk = next((c for c in self.chunks if c.doc_id == "icar-safe-pesticide-stewardship"), None)
                if safety_chunk:
                    retrieved = [(safety_chunk, 0.78)] + retrieved[: max(1, top_k - 1)]

        if not retrieved or retrieved[0][1] < 0.08:
            answer = (
                "इस प्रश्न के लिए हमारे सत्यापित ICAR/कृषि विश्वविद्यालय डेटाबेस में सीधा दस्तावेज़ नहीं मिला। "
                "कृपया फसल का नाम, रोग के लक्षण और अपना बिहार जिला लिखें, या स्थानीय **कृषि विज्ञान केंद्र (KVK)** "
                "अथवा **किसान कॉल सेंटर (1800-180-1551)** से प्रमाणित जानकारी प्राप्त करें।"
                if lang == "hi"
                else "I could not find a strongly matching entry in our verified ICAR / agricultural university knowledge base. "
                "Please specify the crop name, Bihar district, and leaf symptoms, or consult your district **KVK** "
                "or **Kisan Call Centre (1800-180-1551)** for verified guidance."
            )
            return {
                "answer": answer,
                "language": lang,
                "confidence": 0.25,
                "needs_clarification": True,
                "dosage_safety_triggered": is_dosage,
                "llm_mode": "verified_local_rag",
                "sources": [],
                "follow_up_questions": (
                    ["आलू में पछेती झुलसा की रोकथाम", "बिहार KVK हेल्पलाइन नंबर"]
                    if lang == "hi"
                    else ["Potato late blight prevention", "Bihar KVK helpline contacts"]
                ),
            }

        sources = [
            {
                "doc_id": chunk.doc_id,
                "title": chunk.title_hi if lang == "hi" else chunk.title_en,
                "source": chunk.source,
                "source_url": chunk.source_url,
                "relevance": round(float(min(0.99, max(0.0, score))), 3),
            }
            for chunk, score in retrieved
        ]

        top_score = float(retrieved[0][1])
        confidence = round(float(min(0.94, max(0.45, 0.42 + top_score * 0.55))), 3)

        # Try OpenAI-compatible LLM when configured
        llm_mode = "verified_local_rag"
        answer_text: Optional[str] = None
        if self.openai_api_key:
            answer_text = self._try_generate_llm(
                question=cleaned_q,
                lang=lang,
                retrieved=retrieved,
                crop_hint=crop_hint or "Not specified",
                district=district_label,
            )
            if answer_text:
                llm_mode = f"openai:{self.openai_model}"

        if not answer_text:
            answer_text = self._build_grounded_rag_answer(
                lang=lang,
                retrieved=retrieved,
                is_dosage=is_dosage,
                district=district,
                crop_hint=crop_hint,
            )

        follow_ups = self._suggest_follow_ups(retrieved[0][0], lang)

        return {
            "answer": answer_text,
            "language": lang,
            "confidence": confidence,
            "needs_clarification": False,
            "dosage_safety_triggered": is_dosage,
            "llm_mode": llm_mode,
            "sources": sources,
            "follow_up_questions": follow_ups,
        }

    def _try_generate_llm(
        self,
        question: str,
        lang: str,
        retrieved: List[Tuple[KBChunk, float]],
        crop_hint: str,
        district: str,
    ) -> Optional[str]:
        context_blocks: List[str] = []
        for idx, (chunk, _) in enumerate(retrieved, start=1):
            doc = self._get_full_doc(chunk.doc_id)
            body = (doc.get("content_hi") if lang == "hi" else doc.get("content_en")) if doc else (
                chunk.text_hi if lang == "hi" else chunk.text_en
            )
            context_blocks.append(f"[{idx}] {chunk.title_en} (Source: {chunk.source})\n{body}")

        target_language = "simple Devanagari Hindi (हिन्दी)" if lang == "hi" else "clear, simple English"
        context_str = "\n\n".join(context_blocks)
        prompt_text = (
            self.prompt.format(
                target_language=target_language,
                context=context_str,
                crop_hint=crop_hint,
                district=district,
                question=question,
            )
            if self.prompt is not None
            else SYSTEM_PROMPT_TEMPLATE.format(
                target_language=target_language,
                context=context_str,
                crop_hint=crop_hint,
                district=district,
                question=question,
            )
        )
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(
                    f"{self.openai_base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self.openai_api_key}"},
                    json={
                        "model": self.openai_model,
                        "temperature": 0.2,
                        "max_tokens": 550,
                        "messages": [
                            {"role": "system", "content": "You provide strictly grounded, safe agricultural guidance."},
                            {"role": "user", "content": prompt_text},
                        ],
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return data["choices"][0]["message"]["content"].strip()
                logger.warning("LLM API returned HTTP %s; falling back to local grounded RAG.", resp.status_code)
        except Exception as exc:
            logger.warning("LLM generation failed (%s); falling back to local grounded RAG.", exc)
        return None

    def _build_grounded_rag_answer(
        self,
        lang: str,
        retrieved: List[Tuple[KBChunk, float]],
        is_dosage: bool,
        district: Optional[str],
        crop_hint: Optional[str],
    ) -> str:
        primary_chunk = retrieved[0][0]
        primary_doc = self._get_full_doc(primary_chunk.doc_id)
        primary_body = (
            (primary_doc.get("content_hi") if lang == "hi" else primary_doc.get("content_en"))
            if primary_doc
            else (primary_chunk.text_hi if lang == "hi" else primary_chunk.text_en)
        )

        lines: List[str] = []
        if is_dosage:
            if lang == "hi":
                lines.append(
                    "⚠️ **सुरक्षा सूचना (दवा की मात्रा):** मैं बिना प्रमाणित खेत जाँच के रासायनिक दवा की सटीक मात्रा "
                    "(ml/लीटर या ग्राम/एकड़) का अनुमान नहीं देता। हमेशा CIBRC पंजीकृत उत्पाद के आधिकारिक लेबल और "
                    "स्थानीय **कृषि विज्ञान केंद्र (KVK)** या **किसान कॉल सेंटर (1800-180-1551)** से सटीक मात्रा की पुष्टि करें।\n"
                )
            else:
                lines.append(
                    "⚠️ **Dosage Safety Notice:** I do not generate unverified chemical pesticide dosages "
                    "(e.g., ml/L or g/acre). Always follow the official CIBRC product label and confirm exact "
                    "formulation/dosage with your local **Krishi Vigyan Kendra (KVK)** or **Kisan Call Centre (1800-180-1551)**.\n"
                )

        if lang == "hi":
            lines.append(f"**{primary_chunk.title_hi}**")
            if district:
                lines.append(f"_संदर्भ क्षेत्र: {district}, बिहार_")
            lines.append(f"\n{primary_body}")
            if len(retrieved) > 1 and retrieved[1][1] >= 0.25:
                sec = retrieved[1][0]
                lines.append(f"\n**अतिरिक्त सत्यापित संदर्भ — {sec.title_hi}:**\n{sec.text_hi}")
            if not district:
                lines.append("\n💡 _अधिक स्थानीय सलाह के लिए कृपया अपना बिहार जिला भी बताएं (जैसे पटना, नालंदा, मुजफ्फरपुर)।_")
            lines.append(
                f"\n📚 **स्रोत:** {primary_chunk.source}\n"
                "ℹ️ _अस्वीकरण: यह प्रारंभिक कृषि मार्गदर्शन है, प्रयोगशाला निदान नहीं।_"
            )
        else:
            lines.append(f"**{primary_chunk.title_en}**")
            if district:
                lines.append(f"_Region context: {district}, Bihar_")
            lines.append(f"\n{primary_body}")
            if len(retrieved) > 1 and retrieved[1][1] >= 0.25:
                sec = retrieved[1][0]
                lines.append(f"\n**Additional Verified Reference — {sec.title_en}:**\n{sec.text_en}")
            if not district:
                lines.append("\n💡 _Tip: Share your Bihar district (e.g., Patna, Nalanda, Muzaffarpur) for localized KVK guidance._")
            lines.append(
                f"\n📚 **Verified Source:** {primary_chunk.source}\n"
                "ℹ️ _Disclaimer: Preliminary agricultural advisory only — not a confirmed laboratory diagnosis._"
            )
        return "\n".join(lines)

    @staticmethod
    def _suggest_follow_ups(chunk: KBChunk, lang: str) -> List[str]:
        crop = chunk.crop_hi if lang == "hi" else chunk.crop
        if lang == "hi":
            return [
                f"{crop} में सुरक्षित कीटनाशक छिड़काव के नियम क्या हैं?",
                "मेरे जिले के कृषि विज्ञान केंद्र (KVK) व हेल्पलाइन की जानकारी दें",
                "बेहतर AI जाँच के लिए पत्ती की फ़ोटो कैसे लें?",
            ]
        return [
            f"What are safe IPM & spray precautions for {crop}?",
            "Show Bihar KVK and toll-free farmer helpline details",
            "How should I take a clear leaf photo for screening?",
        ]
