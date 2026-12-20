const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

export function getToken() {
  return localStorage.getItem("access_token");
}

export function setToken(token) {
  localStorage.setItem("access_token", token);
}

export function clearToken() {
  localStorage.removeItem("access_token");
  localStorage.removeItem("user_email");
}

export function getUserEmail() {
  return localStorage.getItem("user_email") || "";
}

export function setUserEmail(email) {
  if (email) {
    localStorage.setItem("user_email", email);
  }
}

export async function apiRequest(path, { method = "GET", body } = {}) {
  const headers = {
    "Content-Type": "application/json",
  };

  const token = getToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Unable to connect to the server. Please try again later.");
  }

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    let safeMessage = "Request failed. Please check your input.";
    if (response.status >= 500) {
      safeMessage = "Something went wrong on our end. Please try again later.";
    } else if (typeof data.error === "string" && data.error.trim()) {
      safeMessage = data.error;
    }
    const err = new Error(safeMessage);
    err.status = response.status;
    throw err;
  }

  return data;
}
