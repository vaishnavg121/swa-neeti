import createClient from "openapi-fetch";
import type { paths } from "./generated";

export function getApiBaseUrl() {
  const url = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (url && url.trim() !== "") {
    let cleanUrl = url.trim().replace(/\/+$/, "");
    if (cleanUrl.includes("localhost")) {
      cleanUrl = cleanUrl.replace("localhost", "127.0.0.1");
    }
    return cleanUrl;
  }
  return "http://127.0.0.1:8000";
}

export const API_BASE_URL = getApiBaseUrl();

export const client = createClient<paths>({ baseUrl: API_BASE_URL });

export type ApiError = {
  code?: string;
  message: string;
  details?: unknown;
  httpStatus: number;
};

export function parseApiError(error: unknown, status: number = 500): ApiError {
  if (error && typeof error === "object" && "detail" in error) {
    const detail = (error as { detail: string | unknown }).detail;
    return {
      message: typeof detail === "string" ? detail : "An unexpected server error occurred.",
      details: typeof detail !== "string" ? detail : undefined,
      httpStatus: status,
    };
  }
  return {
    message: "An unexpected network error occurred.",
    httpStatus: status,
  };
}
