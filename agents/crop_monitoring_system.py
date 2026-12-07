"""
agents/crop_monitoring_system.py — 5-Agent LangGraph Field Monitoring Workflow.

Architecture (LangGraph `StateGraph`):
  1. Agent 1: `image_analysis`          — Validates image, checks sharpness/brightness, runs OpenCV leaf segmentation.
  2. Agent 2: `disease_classification`  — Runs `CropDiseasePredictor` (trained CNN or labelled Demo Mode) + unknown rejection.
  3. Agent 3: `weather_monitoring`      — Evaluates Bihar district temperature/humidity/rainfall disease risk.
  4. Agent 4: `agricultural_advisory`   — Conditional route:
                                          * If classified confidently -> RAG bilingual verified treatment & prevention.
                                          * If uncertain/unknown      -> Safe cautious verification & photo retake guidance.
  5. Agent 5: `farmer_notification`     — Determines alert priority, flags high-impact cases for human/KVK verification,
                                          and dispatches/prepares SMS/WhatsApp payload (configurable Twilio / WhatsApp API).

Conditional routing handles:
- Invalid / corrupted / non-plant images -> skips classification/RAG directly to safe farmer guidance notification.
- Uncertain predictions (`is_uncertain=True`) -> routes to cautious `uncertain_advisory` branch (NO treatment guess!).
- High-impact or weather-amplified cases -> sets `requires_human_verification=True` and prepares priority alert.
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, TypedDict

import numpy as np
from PIL import Image

from langgraph.graph import END, StateGraph

from agents.farmer_advisory_agent import FarmerAdvisoryAgent
from agents.weather_service import WeatherService, normalize_district
from models.cnn_model import CropDiseasePredictor, analyze_leaf_visuals
from models.disease_catalog import DISCLAIMER_EN, DISCLAIMER_HI

logger = logging.getLogger(__name__)


class AgentTraceEntry(TypedDict):
    agent_id: str
    agent_name_en: str
    agent_name_hi: str
    status: str
    duration_ms: float
    summary_en: str
    summary_hi: str
    route_taken: Optional[str]


class AgentState(TypedDict, total=False):
    # Inputs
    image_path: str
    crop_hint: Optional[str]
    district: str
    language: str
    farmer_phone: Optional[str]
    # Agent 1 outputs
    image_valid: bool
    image_error: Optional[str]
    visual_metrics: Dict[str, Any]
    # Agent 2 outputs
    disease_prediction: Dict[str, Any]
    is_uncertain: bool
    # Agent 3 outputs
    weather_data: Dict[str, Any]
    weather_risk_level: str
    # Agent 4 outputs
    advisory_result: Dict[str, Any]
    advisory_text: str
    citations: List[Dict[str, Any]]
    requires_human_verification: bool
    # Agent 5 outputs
    alert_level: str
    should_create_alert: bool
    notification: Dict[str, Any]
    # Observability
    agent_trace: List[AgentTraceEntry]
    errors: List[str]


class CropMonitoringSystem:
    """Orchestrates the 5-agent LangGraph monitoring workflow with full tracing & error handling."""

    def __init__(
        self,
        predictor: Optional[CropDiseasePredictor] = None,
        advisory_agent: Optional[FarmerAdvisoryAgent] = None,
        weather_service: Optional[WeatherService] = None,
    ) -> None:
        self.predictor = predictor or CropDiseasePredictor()
        self.advisory_agent = advisory_agent or FarmerAdvisoryAgent()
        self.weather_service = weather_service or WeatherService()
        self.twilio_configured = bool(
            os.getenv("TWILIO_ACCOUNT_SID") and os.getenv("TWILIO_AUTH_TOKEN") and os.getenv("TWILIO_FROM_NUMBER")
        )
        self.whatsapp_configured = bool(
            os.getenv("WHATSAPP_API_TOKEN") and os.getenv("WHATSAPP_PHONE_NUMBER_ID")
        )
        self.graph = self._build_graph()

    def _build_graph(self) -> Any:
        workflow = StateGraph(AgentState)

        workflow.add_node("image_analysis", self.image_analysis_agent)
        workflow.add_node("disease_classification", self.disease_classification_agent)
        workflow.add_node("weather_monitoring", self.weather_monitoring_agent)
        workflow.add_node("agricultural_advisory", self.agricultural_advisory_agent)
        workflow.add_node("uncertain_advisory", self.uncertain_advisory_agent)
        workflow.add_node("farmer_notification", self.farmer_notification_agent)

        workflow.set_entry_point("image_analysis")

        # Conditional edge 1: Invalid image bypasses classification directly to notification
        workflow.add_conditional_edges(
            "image_analysis",
            self._route_after_image_analysis,
            {
                "valid": "disease_classification",
                "invalid": "farmer_notification",
            },
        )

        workflow.add_edge("disease_classification", "weather_monitoring")

        # Conditional edge 2: Uncertain / unknown prediction gets cautious verification route
        workflow.add_conditional_edges(
            "weather_monitoring",
            self._route_after_weather,
            {
                "confident": "agricultural_advisory",
                "uncertain": "uncertain_advisory",
            },
        )

        workflow.add_edge("agricultural_advisory", "farmer_notification")
        workflow.add_edge("uncertain_advisory", "farmer_notification")
        workflow.add_edge("farmer_notification", END)

        return workflow.compile()

    @staticmethod
    def _route_after_image_analysis(state: AgentState) -> Literal["valid", "invalid"]:
        return "valid" if state.get("image_valid", False) else "invalid"

    @staticmethod
    def _route_after_weather(state: AgentState) -> Literal["confident", "uncertain"]:
        return "uncertain" if state.get("is_uncertain", True) else "confident"

    # ------------------------------------------------------------------
    # Agent 1: Image Analysis
    # ------------------------------------------------------------------
    def image_analysis_agent(self, state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        trace = list(state.get("agent_trace", []))
        errors = list(state.get("errors", []))
        img_path = Path(state["image_path"])

        try:
            if not img_path.exists():
                raise FileNotFoundError(f"Image file not found: {img_path}")
            with Image.open(img_path) as im:
                rgb = np.asarray(im.convert("RGB"), dtype=np.uint8)
            metrics = analyze_leaf_visuals(rgb)
            ms = round((time.perf_counter() - t0) * 1000, 1)
            issues = metrics.get("quality_issues", [])
            summary_en = (
                f"Analyzed {metrics['width']}×{metrics['height']}px leaf photo — "
                f"foliage {metrics['vegetation_coverage_pct']}%, green {metrics['healthy_green_pct']}%, "
                f"estimated damaged {metrics['estimated_damaged_pct']}%, sharpness {metrics['sharpness_score']}/100."
            )
            summary_hi = (
                f"{metrics['width']}×{metrics['height']}px फ़ोटो विश्लेषित — "
                f"पत्ती क्षेत्र {metrics['vegetation_coverage_pct']}%, हरापन {metrics['healthy_green_pct']}%, "
                f"अनुमानित क्षति {metrics['estimated_damaged_pct']}%, स्पष्टता {metrics['sharpness_score']}/100।"
            )
            trace.append(
                {
                    "agent_id": "agent_1_image_analysis",
                    "agent_name_en": "Agent 1: Image Analysis",
                    "agent_name_hi": "एजेंट 1: छवि विश्लेषण",
                    "status": "warning" if issues else "completed",
                    "duration_ms": ms,
                    "summary_en": summary_en,
                    "summary_hi": summary_hi,
                    "route_taken": "disease_classification",
                }
            )
            return {
                **state,
                "image_valid": True,
                "image_error": None,
                "visual_metrics": metrics,
                "agent_trace": trace,
                "errors": errors,
            }
        except Exception as exc:
            ms = round((time.perf_counter() - t0) * 1000, 1)
            errors.append(f"image_analysis: {exc}")
            trace.append(
                {
                    "agent_id": "agent_1_image_analysis",
                    "agent_name_en": "Agent 1: Image Analysis",
                    "agent_name_hi": "एजेंट 1: छवि विश्लेषण",
                    "status": "failed",
                    "duration_ms": ms,
                    "summary_en": f"Could not decode image: {exc}",
                    "summary_hi": f"फ़ोटो पढ़ने में त्रुटि: {exc}",
                    "route_taken": "farmer_notification",
                }
            )
            return {
                **state,
                "image_valid": False,
                "image_error": str(exc),
                "is_uncertain": True,
                "requires_human_verification": True,
                "agent_trace": trace,
                "errors": errors,
            }

    # ------------------------------------------------------------------
    # Agent 2: Disease Classification
    # ------------------------------------------------------------------
    def disease_classification_agent(self, state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        trace = list(state.get("agent_trace", []))
        errors = list(state.get("errors", []))
        try:
            pred = self.predictor.predict(
                state["image_path"],
                crop_hint=state.get("crop_hint"),
                visual_metrics=state.get("visual_metrics"),
            )
            is_uncertain = bool(pred["is_uncertain"])
            ms = round((time.perf_counter() - t0) * 1000, 1)
            conf_pct = round(pred["confidence"] * 100, 1)
            trace.append(
                {
                    "agent_id": "agent_2_disease_classification",
                    "agent_name_en": "Agent 2: Disease Classification",
                    "agent_name_hi": "एजेंट 2: रोग वर्गीकरण",
                    "status": "uncertain" if is_uncertain else "completed",
                    "duration_ms": ms,
                    "summary_en": (
                        f"Rejected as uncertain ({conf_pct}% confidence) — routed to safe verification."
                        if is_uncertain
                        else f"Screened as {pred['disease_name']} ({conf_pct}%, severity: {pred['severity']}, mode: {pred['model_mode']})."
                    ),
                    "summary_hi": (
                        f"कम विश्वास ({conf_pct}%) के कारण अस्पष्ट चिन्हित — सुरक्षित पुष्टि हेतु भेजा गया।"
                        if is_uncertain
                        else f"संभावित पहचान: {pred['disease_name_hi']} ({conf_pct}%, गंभीरता: {pred['severity']}, मोड: {pred['model_mode']})।"
                    ),
                    "route_taken": "weather_monitoring",
                }
            )
            return {
                **state,
                "disease_prediction": pred,
                "is_uncertain": is_uncertain,
                "requires_human_verification": bool(pred.get("requires_human_verification", False)),
                "agent_trace": trace,
                "errors": errors,
            }
        except Exception as exc:
            ms = round((time.perf_counter() - t0) * 1000, 1)
            errors.append(f"disease_classification: {exc}")
            fallback = self.predictor._build_uncertain_result(
                reason_en=f"Inference error: {exc}",
                reason_hi="मॉडल विश्लेषण के दौरान त्रुटि हुई।",
                confidence=0.0,
                entropy=2.5,
                metrics=state.get("visual_metrics", {}),
                top_predictions=[],
                crop_hint=state.get("crop_hint"),
            )
            trace.append(
                {
                    "agent_id": "agent_2_disease_classification",
                    "agent_name_en": "Agent 2: Disease Classification",
                    "agent_name_hi": "एजेंट 2: रोग वर्गीकरण",
                    "status": "failed",
                    "duration_ms": ms,
                    "summary_en": f"Classification error handled safely: {exc}",
                    "summary_hi": "रोग वर्गीकरण में त्रुटि; सुरक्षित अस्पष्ट मोड में भेजा गया।",
                    "route_taken": "weather_monitoring",
                }
            )
            return {
                **state,
                "disease_prediction": fallback,
                "is_uncertain": True,
                "requires_human_verification": True,
                "agent_trace": trace,
                "errors": errors,
            }

    # ------------------------------------------------------------------
    # Agent 3: Weather Monitoring
    # ------------------------------------------------------------------
    def weather_monitoring_agent(self, state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        trace = list(state.get("agent_trace", []))
        district = normalize_district(state.get("district"))
        weather = self.weather_service.get_district_weather(district)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        next_route = "uncertain_advisory" if state.get("is_uncertain", True) else "agricultural_advisory"

        trace.append(
            {
                "agent_id": "agent_3_weather_monitoring",
                "agent_name_en": "Agent 3: Weather Monitoring",
                "agent_name_hi": "एजेंट 3: मौसम निगरानी",
                "status": "completed",
                "duration_ms": ms,
                "summary_en": (
                    f"{weather['district']}, Bihar: {weather['temperature_c']}°C, RH {weather['humidity_pct']}%, "
                    f"rain {weather['rainfall_mm']} mm — outbreak risk: {weather['overall_risk']} "
                    f"({'live' if weather['is_live'] else 'regional baseline'})."
                ),
                "summary_hi": (
                    f"{weather['district_hi']}, बिहार: {weather['temperature_c']}°C, नमी {weather['humidity_pct']}%, "
                    f"वर्षा {weather['rainfall_mm']} मिमी — रोग जोखिम: {weather['overall_risk']} "
                    f"({'लाइव' if weather['is_live'] else 'क्षेत्रीय आधार डेटा'})।"
                ),
                "route_taken": next_route,
            }
        )
        return {
            **state,
            "district": weather["district"],
            "weather_data": weather,
            "weather_risk_level": weather["overall_risk"],
            "agent_trace": trace,
        }

    # ------------------------------------------------------------------
    # Agent 4A: Agricultural Advisory (Confident Classification Branch)
    # ------------------------------------------------------------------
    def agricultural_advisory_agent(self, state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        trace = list(state.get("agent_trace", []))
        pred = state["disease_prediction"]
        lang = "hi" if str(state.get("language", "hi")).lower().startswith("h") else "en"
        district = state.get("district", "Patna")
        weather = state.get("weather_data", {})

        disease_key = pred["disease_key"]
        question = (
            f"{pred['crop_name']} {pred['disease_name']} symptoms organic treatment prevention for {district} Bihar"
        )
        rag_res = self.advisory_agent.query(
            question=question,
            language=lang,
            crop_hint=pred.get("crop_name"),
            district=district,
            disease_key=disease_key if "healthy" not in disease_key.lower() else "Healthy___Crop_Care",
            top_k=3,
        )

        # Require human/KVK review if high severity OR moderate severity amplified by high humidity weather risk
        severity = pred.get("severity", "unknown")
        requires_human = bool(
            state.get("requires_human_verification", False)
            or severity in {"high", "critical"}
            or (severity == "moderate" and weather.get("overall_risk") == "high")
        )
        ms = round((time.perf_counter() - t0) * 1000, 1)
        trace.append(
            {
                "agent_id": "agent_4_agricultural_advisory",
                "agent_name_en": "Agent 4: Agricultural Advisory (RAG)",
                "agent_name_hi": "एजेंट 4: कृषि सलाह (RAG)",
                "status": "completed",
                "duration_ms": ms,
                "summary_en": (
                    f"Retrieved {len(rag_res['sources'])} verified ICAR/SAU citation(s) "
                    f"via {rag_res['llm_mode']}. Human verification required: {requires_human}."
                ),
                "summary_hi": (
                    f"{len(rag_res['sources'])} सत्यापित ICAR/कृषि विश्वविद्यालय स्रोत प्राप्त "
                    f"(मोड: {rag_res['llm_mode']})। विशेषज्ञ पुष्टि आवश्यक: {'हाँ' if requires_human else 'नहीं'}।"
                ),
                "route_taken": "farmer_notification",
            }
        )
        return {
            **state,
            "advisory_result": rag_res,
            "advisory_text": rag_res["answer"],
            "citations": rag_res["sources"],
            "requires_human_verification": requires_human,
            "agent_trace": trace,
        }

    # ------------------------------------------------------------------
    # Agent 4B: Uncertain Advisory (Conditional Fallback Branch)
    # ------------------------------------------------------------------
    def uncertain_advisory_agent(self, state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        trace = list(state.get("agent_trace", []))
        lang = "hi" if str(state.get("language", "hi")).lower().startswith("h") else "en"
        pred = state.get("disease_prediction", {})
        weather = state.get("weather_data", {})
        kvk = weather.get("kvk_center", "District KVK, Bihar")

        rag_res = self.advisory_agent.query(
            question="how to take clear leaf photo and Bihar KVK helpline",
            language=lang,
            district=state.get("district", "Patna"),
            disease_key="General___Photo_Guide",
            top_k=2,
        )
        if lang == "hi":
            advisory = (
                "⚠️ **अस्पष्ट पहचान — कोई भी दवा न छिड़कें**\n\n"
                f"{pred.get('rejection_reason_hi', 'फ़ोटो से रोग की स्पष्ट पहचान नहीं हो सकी।')}\n\n"
                "**अगले सुरक्षित कदम:**\n"
                "1. दिन की साफ रोशनी में एक प्रभावित पत्ती की 15–25 सेमी दूरी से साफ फ़ोटो दोबारा अपलोड करें।\n"
                "2. ऊपर दिए गए ड्रॉपडाउन में अपनी सही **फसल चुनें**।\n"
                f"3. यह मामला **मानव कृषि विशेषज्ञ (KVK) समीक्षा** हेतु चिन्हित किया गया है। आप **{kvk}** "
                "या किसान कॉल सेंटर **1800-180-1551** से भी संपर्क कर सकते हैं।\n\n"
                f"ℹ️ _{DISCLAIMER_HI}_"
            )
        else:
            advisory = (
                "⚠️ **Uncertain Screening — Do NOT Apply Any Spray Yet**\n\n"
                f"{pred.get('rejection_reason_en', 'The image could not be confidently matched to a known disease.')}\n\n"
                "**Recommended Safe Steps:**\n"
                "1. Retake a sharp close-up of a single affected leaf (15–25 cm away) in natural daylight against a plain background.\n"
                "2. Explicitly select your **crop type** before scanning.\n"
                f"3. This record is flagged for **human agronomist review**. Contact **{kvk}** "
                "or toll-free Kisan Call Centre **1800-180-1551**.\n\n"
                f"ℹ️ _{DISCLAIMER_EN}_"
            )

        ms = round((time.perf_counter() - t0) * 1000, 1)
        trace.append(
            {
                "agent_id": "agent_4_uncertain_advisory",
                "agent_name_en": "Agent 4: Cautious Verification Advisory",
                "agent_name_hi": "एजेंट 4: सतर्क पुष्टि सलाह",
                "status": "warning",
                "duration_ms": ms,
                "summary_en": "Conditional uncertain branch triggered — withheld treatment guess and requested KVK/photo verification.",
                "summary_hi": "अस्पष्ट शाखा सक्रिय — बिना पुष्टि उपचार नहीं दिया गया; साफ फ़ोटो/KVK समीक्षा का सुझाव।",
                "route_taken": "farmer_notification",
            }
        )
        return {
            **state,
            "advisory_result": rag_res,
            "advisory_text": advisory,
            "citations": rag_res.get("sources", []),
            "requires_human_verification": True,
            "agent_trace": trace,
        }

    # ------------------------------------------------------------------
    # Agent 5: Farmer Notification
    # ------------------------------------------------------------------
    def farmer_notification_agent(self, state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        trace = list(state.get("agent_trace", []))
        district = state.get("district", "Patna")
        weather = state.get("weather_data", {})
        kvk = weather.get("kvk_center", "District KVK, Bihar")

        if not state.get("image_valid", False):
            alert_level = "moderate"
            should_alert = False
            title_en = "Image upload could not be processed"
            title_hi = "फ़ोटो प्रोसेस नहीं हो सकी"
            msg_en = f"Error reading image ({state.get('image_error')}). Please upload a valid JPEG/PNG/WEBP photo."
            msg_hi = "कृपया एक वैध JPEG, PNG या WEBP फ़सल की फ़ोटो दोबारा अपलोड करें।"
            requires_human = True
        else:
            pred = state["disease_prediction"]
            sev = pred.get("severity", "unknown")
            requires_human = bool(state.get("requires_human_verification", False))
            if sev == "critical":
                alert_level = "critical"
                should_alert = True
            elif sev == "high" or (sev == "moderate" and weather.get("overall_risk") == "high"):
                alert_level = "high"
                should_alert = True
            elif pred.get("is_uncertain"):
                alert_level = "moderate"
                should_alert = True
            elif sev == "moderate":
                alert_level = "moderate"
                should_alert = True
            else:
                alert_level = "low"
                should_alert = False

            if pred.get("is_uncertain"):
                title_en = f"Manual Review Requested — {district}"
                title_hi = f"विशेषज्ञ समीक्षा आवश्यक — {weather.get('district_hi', district)}"
                msg_en = f"An uploaded crop photo in {district} had low confidence and awaits agronomist/KVK review ({kvk})."
                msg_hi = f"{weather.get('district_hi', district)} में अपलोड फ़ोटो की स्पष्टता कम है; {kvk} समीक्षा हेतु चिन्हित।"
            elif sev == "healthy":
                title_en = f"Healthy Leaf Screened — {pred['crop_name']}"
                title_hi = f"स्वस्थ पत्ती जाँच — {pred['crop_name_hi']}"
                msg_en = f"No visible disease detected on {pred['crop_name']}. Continue regular scouting in {district}."
                msg_hi = f"{pred['crop_name_hi']} की पत्ती स्वस्थ दिखी। {weather.get('district_hi', district)} में नियमित निगरानी जारी रखें।"
            else:
                title_en = f"{alert_level.upper()} Risk: {pred['disease_name']} ({district})"
                title_hi = f"सतर्कता: {pred['disease_name_hi']} ({weather.get('district_hi', district)})"
                msg_en = (
                    f"Preliminary screening flagged possible {pred['disease_name']} "
                    f"({round(pred['confidence']*100)}% confidence, severity: {sev}). "
                    f"Weather RH: {weather.get('humidity_pct', 'N/A')}%. "
                    f"{'Pending human KVK verification before chemical action. ' if requires_human else ''}"
                    f"Contact {kvk} or 1800-180-1551."
                )
                msg_hi = (
                    f"प्रारंभिक जाँच में संभावित {pred['disease_name_hi']} "
                    f"({round(pred['confidence']*100)}% विश्वास, गंभीरता: {sev}) मिला। "
                    f"नमी: {weather.get('humidity_pct', 'N/A')}%। "
                    f"{'रासायनिक उपचार से पहले KVK विशेषज्ञ की पुष्टि आवश्यक। ' if requires_human else ''}"
                    f"संपर्क: {kvk} / 1800-180-1551।"
                )

        # Dispatch strategy: High-impact alerts stay queued for agronomist verification before external SMS/WhatsApp
        channel = "in_app"
        delivery_status = "no_alert_needed"
        if should_alert:
            if requires_human:
                delivery_status = "held_for_human_verification"
                channel = "in_app_and_kvk_queue"
            elif self.whatsapp_configured:
                delivery_status = "ready_whatsapp_api"
                channel = "whatsapp"
            elif self.twilio_configured:
                delivery_status = "ready_twilio_sms"
                channel = "sms"
            else:
                delivery_status = "logged_in_app_only"
                channel = "in_app"

        notification = {
            "alert_type": "field_monitoring_escalation" if requires_human else "disease_weather_alert",
            "alert_level": alert_level,
            "should_create_alert": should_alert,
            "channel": channel,
            "delivery_status": delivery_status,
            "requires_human_verification": requires_human,
            "external_providers": {
                "twilio_configured": self.twilio_configured,
                "whatsapp_configured": self.whatsapp_configured,
            },
            "title_en": title_en,
            "title_hi": title_hi,
            "message_en": msg_en,
            "message_hi": msg_hi,
        }

        ms = round((time.perf_counter() - t0) * 1000, 1)
        trace.append(
            {
                "agent_id": "agent_5_farmer_notification",
                "agent_name_en": "Agent 5: Farmer Notification",
                "agent_name_hi": "एजेंट 5: किसान सूचना एवं अलर्ट",
                "status": "completed",
                "duration_ms": ms,
                "summary_en": f"Alert level '{alert_level}' ({delivery_status}) via {channel}.",
                "summary_hi": f"अलर्ट स्तर '{alert_level}' ({delivery_status}), माध्यम: {channel}।",
                "route_taken": "END",
            }
        )
        return {
            **state,
            "alert_level": alert_level,
            "should_create_alert": should_alert,
            "notification": notification,
            "requires_human_verification": requires_human,
            "agent_trace": trace,
        }

    def run(
        self,
        image_path: str | Path,
        crop_hint: Optional[str] = None,
        district: str = "Patna",
        language: str = "hi",
        farmer_phone: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute the full compiled 5-agent LangGraph StateGraph workflow."""
        initial_state: AgentState = {
            "image_path": str(image_path),
            "crop_hint": crop_hint,
            "district": normalize_district(district),
            "language": language,
            "farmer_phone": farmer_phone,
            "agent_trace": [],
            "errors": [],
        }
        final_state = self.graph.invoke(initial_state)
        return dict(final_state)
