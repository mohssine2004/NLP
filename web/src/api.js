// Le proxy demande une clé sur /api, gardée dans un cookie que JavaScript ne peut pas lire.
// Si elle manque ou a changé, on en demande une nouvelle puis on renvoie la requête une fois.
export async function api(url, options) {
  const response = await fetch(url, options);
  if (response.status !== 401) return response;
  await fetch("/acces", { cache: "no-store", signal: options?.signal });
  return fetch(url, options);
}
