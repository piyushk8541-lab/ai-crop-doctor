export type Language = "hi" | "en";

export interface UserProfile {
  id: number;
  name: string;
  email: string;
  phone_masked?: string | null;
  role: "farmer" | "agronomist" | "admin" | string;
  district: string;
  state: string;
  coarse_lat?: number | null;
  coarse_lng?: number | null;
  language: string;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: UserProfile;
}

export interface TopPrediction {
  disease_key: string;
  disease_name: string;
  disease_name_hi?: string | null;
  crop: string;
  confidence: number;
}

export interface Citation {
  doc_id: string;
  title: string;
  source: string;
  source_url?: string;
  relevance: number;
}

export interface AgentTraceEntry {
  agent_id: string;
  agent_name_en: string;
  agent_name_hi: string;
  status: string;
  duration_ms: number;
  summary_en: string;
  summary_hi: string;
  route_taken?: string | null;
}

export interface VisualMetrics {
  width?: number;
  height?: number;
  sharpness_score?: number;
  laplacian_variance?: number;
  brightness?: number;
  vegetation_coverage_pct?: number;
  leaf_mask_coverage_pct?: number;
  healthy_green_pct?: number;
  chlorosis_yellow_pct?: number;
  rust_pustule_pct?: number;
  necrosis_lesion_pct?: number;
  gray_white_patch_pct?: number;
  estimated_damaged_pct?: number;
  distinct_lesion_spots?: number;
  is_likely_plant?: boolean;
  is_blurry?: boolean;
  quality_issues?: string[];
}

export interface WeatherContextMini {
  district: string;
  district_hi?: string;
  temperature_c?: number;
  humidity_pct?: number;
  rainfall_mm?: number;
  overall_risk?: string;
  kvk_center?: string;
  is_live?: boolean;
  advisory_en?: string;
  advisory_hi?: string;
}

export interface DetectionRecord {
  id: number;
  crop_name: string;
  district: string;
  disease_key: string;
  disease_name: string;
  disease_name_hi?: string | null;
  confidence: number;
  severity: "healthy" | "low" | "moderate" | "high" | "critical" | "unknown" | string;
  is_uncertain: boolean;
  model_mode: string;
  model_version: string;
  is_demo_mode: boolean;
  image_filename: string;
  image_url: string;
  symptoms_en?: string | null;
  symptoms_hi?: string | null;
  treatment_en?: string | null;
  treatment_hi?: string | null;
  prevention_en?: string | null;
  prevention_hi?: string | null;
  top_predictions: TopPrediction[];
  visual_metrics: VisualMetrics;
  citations: Citation[];
  weather_context?: WeatherContextMini | null;
  agent_trace: AgentTraceEntry[];
  requires_human_verification: boolean;
  verification_status: "auto" | "pending" | "verified" | "flagged" | "overridden" | string;
  verification_notes?: string | null;
  verified_at?: string | null;
  detected_at: string;
  disclaimer_en: string;
  disclaimer_hi: string;
  demo_notice_en?: string | null;
  demo_notice_hi?: string | null;
}

export interface MonitorFieldResult {
  detection: DetectionRecord;
  advisory_text: string;
  weather: DistrictWeather;
  notification: {
    alert_type: string;
    alert_level: string;
    should_create_alert: boolean;
    channel: string;
    delivery_status: string;
    requires_human_verification: boolean;
    title_en: string;
    title_hi: string;
    message_en: string;
    message_hi: string;
  };
  alert_created_id?: number | null;
  requires_human_verification: boolean;
  agent_trace: AgentTraceEntry[];
  errors: string[];
}

export interface AdvisoryRecord {
  id?: number | null;
  question: string;
  answer: string;
  language: string;
  sources: Citation[];
  confidence: number;
  needs_clarification: boolean;
  dosage_safety_triggered?: boolean;
  llm_mode: string;
  follow_up_questions?: string[];
  created_at: string;
  crop_context?: string | null;
  district?: string | null;
}

export interface AlertItem {
  id: number;
  district: string;
  crop_name?: string | null;
  alert_type: string;
  title_en: string;
  title_hi?: string | null;
  message_en: string;
  message_hi?: string | null;
  severity: string;
  channel: string;
  requires_human_verification: boolean;
  is_read: boolean;
  detection_id?: number | null;
  sent_at: string;
}

export interface DiseaseRisk {
  disease_key: string;
  crop_en: string;
  crop_hi: string;
  disease_en: string;
  disease_hi: string;
  risk_score: number;
  risk_level: string;
  trigger_en: string;
  trigger_hi: string;
}

export interface ForecastDay {
  day_offset: number;
  label_en: string;
  label_hi: string;
  temp_c: number;
  humidity_pct: number;
  rain_mm: number;
  top_risk_level: string;
}

export interface DistrictWeather {
  district: string;
  district_hi: string;
  state: string;
  agro_climatic_zone: string;
  kvk_center: string;
  major_crops: string[];
  coarse_lat: number;
  coarse_lng: number;
  temperature_c: number;
  humidity_pct: number;
  rainfall_mm: number;
  wind_kmh: number;
  condition_en: string;
  condition_hi: string;
  overall_risk: string;
  advisory_en: string;
  advisory_hi: string;
  disease_risks: DiseaseRisk[];
  forecast: ForecastDay[];
  is_live: boolean;
  data_source: string;
  observed_at: string;
}

export interface SampleImageItem {
  id: string;
  filename: string;
  crop: string;
  crop_hi: string;
  label_en: string;
  label_hi: string;
  description_en: string;
  description_hi: string;
  image_url: string;
}

export interface DashboardSummary {
  kpis: {
    total_scans: number;
    healthy_scans: number;
    high_risk_scans: number;
    pending_reviews: number;
    unread_alerts: number;
    total_advisories: number;
    total_fields: number;
    knowledge_docs: number;
  };
  model_mode: string;
  severity_breakdown: Record<string, number>;
  crop_breakdown: Array<{ crop: string; count: number }>;
  weather: DistrictWeather;
  recent_detections: DetectionRecord[];
  recent_alerts: AlertItem[];
}

export interface HealthStatus {
  status: string;
  database: { connected: boolean; dialect: string };
  model: {
    model_mode: string;
    model_version: string;
    backbone: string;
    torch_available: boolean;
    trained_checkpoint_loaded: boolean;
    num_catalog_classes: number;
    confidence_threshold: number;
  };
  model_mode: string;
  rag: {
    documents_indexed: number;
    chunks_indexed: number;
    vector_backend: string;
    embedding_backend: string;
    llm_mode: string;
  };
  agents: {
    framework: string;
    workflow_nodes: string[];
    ready: boolean;
  };
  rate_limit_rpm: number;
}

export interface KnowledgeDocument {
  id: number;
  doc_key: string;
  crop: string;
  crop_hi?: string | null;
  disease_key?: string | null;
  title_en: string;
  title_hi?: string | null;
  source: string;
  source_url?: string | null;
  source_type: string;
  region?: string | null;
  keywords: string[];
  content_en: string;
  content_hi: string;
  is_verified: boolean;
  created_at: string;
}

export interface AdminOverview {
  stats: {
    total_users: number;
    total_scans: number;
    pending_verifications: number;
    verified_scans: number;
    total_alerts: number;
    total_advisories: number;
    knowledge_documents: number;
  };
  district_distribution: Array<{ district: string; count: number }>;
  model_status: HealthStatus["model"];
  rag_status: HealthStatus["rag"];
  pending_queue: DetectionRecord[];
}

export interface FieldPlot {
  id: number;
  name: string;
  crop_type: string;
  area_hectares?: number | null;
  district: string;
  sowing_date?: string | null;
  created_at: string;
}
