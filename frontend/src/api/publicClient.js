const API_URL = import.meta.env.VITE_API_URL || "/api";

export async function publicApi(path) {
  let response;
  try {
    response = await fetch(`${API_URL}${path}`);
  } catch {
    throw new Error("Impossible de joindre le serveur.");
  }
  if (!response.ok) {
    let detail = "Ressource introuvable.";
    try {
      const data = await response.json();
      detail = data.detail || detail;
    } catch {
      /* ignore */
    }
    throw new Error(typeof detail === "string" ? detail : "Ressource introuvable.");
  }
  if (response.status === 204) return null;
  return response.json();
}
