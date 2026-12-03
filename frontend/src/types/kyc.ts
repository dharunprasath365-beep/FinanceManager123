export interface DocumentRecord {
  id: string;
  customer_id: string;
  document_type: string;
  document_number_masked: string | null;
  front_mime: string;
  back_mime: string | null;
  is_active: boolean;
  uploaded_at: string;
}

export interface PhotoRecord {
  id: string;
  customer_id: string;
  mime_type: string;
  captured_at: string;
  uploaded_at: string;
  is_active: boolean;
}

export interface KycRecord {
  id: string;
  customer_id: string;
  document_id: string | null;
  photo_id: string | null;
  status: string;
  face_match_status: string;
  face_match_score: string | null;
  face_match_provider: string | null;
  face_match_details: Record<string, string> | null;
  decision_by: string | null;
  decision_at: string | null;
  decision_reason: string | null;
  attempt_number: number;
  created_at: string;
  updated_at: string;
}

export interface ConsentRecord {
  id: string;
  customer_id: string;
  consent_type: string;
  consent_text: Record<string, string>;
  consented_at: string;
  withdrawn_at: string | null;
}

export interface FaceMatchResult {
  status: string;
  score: string | null;
  provider: string;
  details: Record<string, string>;
}
