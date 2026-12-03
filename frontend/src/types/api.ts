export interface HealthResponse {
  status: string;
  database: string;
  environment: string;
  version: string;
  timestamp: string;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details: unknown;
  };
}
