/**
 * Turn an Axios/FastAPI error into a string that is always safe to render.
 *
 * FastAPI returns `detail` as a string for HTTPException, but as an array of
 * objects ({ loc, msg, type }) for request-validation (422) errors. Rendering
 * that array directly in JSX crashes React, so every component uses this.
 */
export function getErrorMessage(err, fallback = "Something went wrong.") {
  const detail = err?.response?.data?.detail;

  if (typeof detail === "string" && detail.trim()) return detail;

  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((item) => {
        if (typeof item === "string") return item;

        const field = Array.isArray(item?.loc)
          ? item.loc.filter((part) => part !== "body" && part !== "query").join(".")
          : "";

        return field ? `${field}: ${item?.msg}` : item?.msg || "Invalid request.";
      })
      .join("\n");
  }

  if (detail && typeof detail === "object") {
    return detail.message || detail.msg || JSON.stringify(detail);
  }

  if (err?.code === "ERR_NETWORK") {
    return "Cannot reach the server. Check that the backend is running.";
  }

  return err?.message || fallback;
}
