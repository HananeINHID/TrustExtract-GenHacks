import htmx from "htmx.org";
import { generateInCloud } from "./ai/cloudInference";
import "./styles/htmx.css";
import "./styles/pairing.css";

const PAIRING_HEADER = "X-TrustExtract-Local-Token";
const configuredApiBase = import.meta.env.VITE_LOCAL_API_BASE_URL?.trim();
const apiBase = import.meta.env.DEV
  ? ""
  : configuredApiBase || "http://127.0.0.1:8000";

function assertLoopbackApiBase(): void {
  if (!apiBase) return;
  const url = new URL(apiBase);
  if (
    !["http:", "https:"].includes(url.protocol) ||
    !["localhost", "127.0.0.1", "[::1]"].includes(url.hostname) ||
    url.username || url.password || url.pathname !== "/" || url.search || url.hash
  ) {
    throw new Error("TrustExtract n'accepte qu'une API locale en boucle locale.");
  }
}

assertLoopbackApiBase();
htmx.config.selfRequestsOnly = false;
htmx.config.allowScriptTags = false;
htmx.config.allowEval = false;
htmx.config.historyEnabled = false;

function apiUrl(path: string): string {
  if (!path.startsWith("/")) throw new Error("Route locale invalide.");
  return `${apiBase}${path}`;
}

function tokenField(): HTMLInputElement | null {
  return document.querySelector<HTMLInputElement>("#pairing-token");
}

function notify(message: string, isError = false): void {
  const notice = document.querySelector<HTMLElement>("#notice");
  if (!notice) return;
  notice.textContent = message;
  notice.classList.toggle("error", isError);
}

document.body.addEventListener("htmx:configRequest", (event) => {
  const detail = (event as CustomEvent).detail as {
    path: string;
    headers: Record<string, string>;
  };
  const requestedPath = detail.path;
  if (!requestedPath.startsWith("/ui/") && !requestedPath.startsWith("/api/")) return;
  detail.path = apiUrl(requestedPath);
  if (
    requestedPath === "/ui/mock" || requestedPath === "/ui/mock-extract" ||
    requestedPath.startsWith("/ui/view/")
  ) return;
  const token = tokenField()?.value.trim();
  if (token) detail.headers[PAIRING_HEADER] = token;
});

document.body.addEventListener("htmx:validateUrl", (event) => {
  const detail = (event as CustomEvent).detail as { url: URL; shouldBlock: boolean };
  const expectedOrigin = apiBase ? new URL(apiBase).origin : window.location.origin;
  if (detail.url.origin !== expectedOrigin && detail.url.origin !== window.location.origin) {
    detail.shouldBlock = true;
  }
});

document.body.addEventListener("htmx:responseError", (event) => {
  const detail = (event as CustomEvent).detail as { xhr?: XMLHttpRequest };
  const xhr = detail.xhr;
  const status = xhr?.status;
  let serverDetail = "";
  try {
    const body = JSON.parse(xhr?.responseText || "") as { detail?: unknown };
    if (typeof body.detail === "string" && body.detail.length <= 240) serverDetail = body.detail;
  } catch { /* Ignore proxy and non-JSON response bodies. */ }
  const text = serverDetail || (status === 401
    ? "Pairing requis : vérifiez le token du compagnon local."
    : status === 403
      ? "Cette origine n'est pas autorisée par le compagnon local."
      : status === 404
        ? "La route demandée est absente du compagnon. Redémarrez-le depuis ce dépôt."
        : status === 413
          ? "Le PDF dépasse la limite de téléversement de 20 Mio."
          : status === 422
            ? "Le PDF ou les champs du formulaire ne sont pas acceptés."
            : status
              ? `Erreur du compagnon local (HTTP ${status}). Consultez son terminal pour le diagnostic technique.`
              : "Compagnon local inaccessible. Vérifiez qu'il fonctionne sur 127.0.0.1:8000.");
  notify(text, true);
});

document.body.addEventListener("click", (event) => {
  const target = event.target;
  if (!(target instanceof Element)) return;
  if (target.closest("[data-mock-mode]")) {
    const input = tokenField();
    if (input) input.value = "";
  }
  const download = target.closest<HTMLAnchorElement>("[data-local-download]");
  if (download) download.href = apiUrl(download.getAttribute("href") || "");
  const exportLink = target.closest<HTMLAnchorElement>("[data-local-export]");
  if (exportLink) {
    event.preventDefault();
    void downloadJsonExport(exportLink);
  }
  if (target.closest("[data-print-receipt]")) window.print();
  const button = target.closest<HTMLButtonElement>("#cloud-extract");
  if (button) {
    event.preventDefault();
    void runCloudExtraction(button);
  }
});

async function downloadJsonExport(link: HTMLAnchorElement): Promise<void> {
  const path = link.getAttribute("href") || "";
  const isMock = path.startsWith("/ui/mock-export/");
  const token = tokenField()?.value.trim();
  if (!isMock && !token) {
    notify("Pairing requis pour exporter le résultat local.", true);
    return;
  }
  try {
    const response = await fetch(apiUrl(path), {
      headers: isMock ? {} : { [PAIRING_HEADER]: token! },
      redirect: "error",
    });
    if (!response.ok) throw new Error("L'export n'a pas pu être généré.");
    const blobUrl = URL.createObjectURL(await response.blob());
    const anchor = document.createElement("a");
    anchor.href = blobUrl;
    anchor.download = response.headers.get("Content-Disposition")?.match(/filename="([^"]+)"/)?.[1]
      || "trustextract-export.json";
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
  } catch {
    notify("L'export n'a pas pu être généré. Vérifiez le compagnon local.", true);
  }
}

async function runCloudExtraction(button: HTMLButtonElement): Promise<void> {
  const sessionId = button.dataset.session;
  const revision = button.dataset.revision;
  const token = tokenField()?.value.trim();
  if (!sessionId || !revision || !token) {
    notify("Pairing requis avant de demander une extraction réelle.", true);
    return;
  }
  button.disabled = true;
  button.textContent = "Extraction en cours…";
  const headers = {
    "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
    [PAIRING_HEADER]: token,
  };
  try {
    const payloadResponse = await fetch(apiUrl("/ui/approved-payload"), {
      method: "POST", headers,
      body: new URLSearchParams({ session_id: sessionId, revision }),
      redirect: "error",
    });
    if (!payloadResponse.ok) throw new Error("L'approbation n'est plus valide. Relisez le document.");
    const payload = await payloadResponse.json();
    const response = await generateInCloud(payload, false);
    const resultResponse = await fetch(apiUrl("/ui/result"), {
      method: "POST",
      headers: { "Content-Type": "application/json", [PAIRING_HEADER]: token },
      body: JSON.stringify({ session_id: sessionId, revision: Number(revision), response }),
      redirect: "error",
    });
    if (!resultResponse.ok) throw new Error("Le résultat n'a pas pu être validé localement.");
    const workspace = document.querySelector<HTMLElement>("#workspace");
    if (workspace) {
      workspace.innerHTML = await resultResponse.text();
      htmx.process(workspace);
    }
    notify("Extraction terminée. La reconstruction a été effectuée localement.");
  } catch (error) {
    notify(error instanceof Error ? error.message : "L'extraction a échoué.", true);
    button.disabled = false;
    button.textContent = "Réessayer l'extraction cloud";
  }
}

void fetch(apiUrl("/ready"), { redirect: "error" })
  .then(async (response) => {
    const body = await response.json();
    const status = document.querySelector<HTMLElement>("#service-status");
    if (status) {
      status.textContent = body.status === "ready" ? "Compagnon prêt" : "Compagnon sans modèle";
      status.classList.toggle("ready", body.status === "ready");
    }
  })
  .catch(() => {
    const status = document.querySelector<HTMLElement>("#service-status");
    if (status) status.textContent = "Compagnon indisponible";
  });
