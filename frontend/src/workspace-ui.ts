// Presentation enhancements for the HTML fragments returned by the companion.
const workspace = document.querySelector<HTMLElement>("#workspace");
const operation = document.querySelector<HTMLElement>("#operation-status");
const categoryNames: Record<string, string> = {
  AGE: "Âge", AMOUNT: "Montant", BUILDINGNUM: "Numéro de bâtiment", CITY: "Ville",
  COMPANY: "Entreprise", CREDITCARDNUMBER: "Carte bancaire", DATE: "Date",
  DRIVERLICENSENUM: "Permis de conduire", EMAIL: "E-mail", GENDER: "Genre",
  GIVENNAME: "Prénom", IDCARDNUM: "Carte d’identité", PASSPORTNUM: "Passeport",
  SALARY: "Salaire", SEX: "Sexe", SOCIALNUM: "Numéro de sécurité sociale",
  STREET: "Rue", SURNAME: "Nom", TAXNUM: "Identifiant fiscal",
  TELEPHONENUM: "Téléphone", TITLE: "Titre", URL: "Adresse web", ZIPCODE: "Code postal",
};
const categoryLabel = (value: string) => categoryNames[value] || value;

function updateWorkspace(): void {
  if (!workspace) return;
  const state = workspace.querySelector<HTMLElement>("[data-workflow]")?.dataset.workflow;
  const step = state === "import" ? 1 : state === "review" ? 2 : state === "approve" ? 3 : state === "results" ? 4 : 0;
  const steps = document.querySelector<HTMLElement>(".workflow-steps");
  if (steps) steps.hidden = step === 0;
  document.querySelectorAll<HTMLElement>("[data-step]").forEach((item) => {
    const number = Number(item.dataset.step);
    item.classList.toggle("completed", number < step);
    if (number === step) item.setAttribute("aria-current", "step");
    else item.removeAttribute("aria-current");
  });
  setupSegments();
}

function setupSegments(): void {
  const filter = workspace?.querySelector<HTMLSelectElement>("[data-category-filter]");
  const search = workspace?.querySelector<HTMLInputElement>("[data-segment-search]");
  const count = workspace?.querySelector<HTMLElement>("[data-segment-count]");
  if (!filter || !search || !count) return;
  const rows = Array.from(workspace!.querySelectorAll<HTMLElement>("[data-segment-category]"));
  workspace?.querySelectorAll<HTMLSelectElement>('select[name="category"]').forEach((select) => {
    for (const option of select.options) option.textContent = categoryLabel(option.value);
  });
  const categories = [...new Set(rows.map((row) => row.dataset.segmentCategory || ""))].sort();
  filter.replaceChildren(new Option("Toutes les catégories", ""));
  for (const category of categories) {
    const total = rows.filter((row) => row.dataset.segmentCategory === category).length;
    filter.add(new Option(`${categoryLabel(category)} (${total})`, category));
  }
  const refresh = () => {
    const query = search.value.trim().toLocaleLowerCase();
    let visible = 0;
    for (const row of rows) {
      const matches = (!filter.value || row.dataset.segmentCategory === filter.value)
        && (!query || (row.querySelector("code")?.textContent || "").toLocaleLowerCase().includes(query));
      row.hidden = !matches;
      if (matches) visible++;
    }
    count.textContent = `${visible} sur ${rows.length} segments`;
  };
  filter.onchange = refresh;
  search.oninput = refresh;
  refresh();
}

function showOperation(message: string, near?: Element | null): void {
  if (!operation) return;
  if (near) near.insertAdjacentElement("afterend", operation);
  operation.textContent = message;
  operation.hidden = false;
}

function clearOperation(): void {
  if (operation) {
    operation.hidden = true;
    operation.textContent = "";
  }
}

function updateFile(input: HTMLInputElement): void {
  const summary = input.closest("form")?.querySelector<HTMLElement>("[data-file-summary]");
  const description = summary?.querySelector<HTMLElement>("[data-file-description]");
  const file = input.files?.[0];
  if (!summary || !description) return;
  summary.hidden = !file;
  if (!file) { description.textContent = ""; return; }
  const pdf = file.name.toLowerCase().endsWith(".pdf");
  const sizeOk = file.size <= 20 * 1024 * 1024;
  const state = !pdf ? "Extension à vérifier" : !sizeOk ? "Taille supérieure à 20 Mio" : "Prêt pour validation locale";
  description.textContent = `${file.name} · ${(file.size / 1024).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} Ko · ${pdf ? "PDF" : "Format inconnu"} · ${state}`;
}

document.addEventListener("change", (event) => {
  const target = event.target;
  if (target instanceof HTMLInputElement && target.id === "pdf-file") updateFile(target);
});
document.addEventListener("click", (event) => {
  const target = event.target;
  if (!(target instanceof Element)) return;
  const navLink = target.closest<HTMLAnchorElement>(".topbar nav a");
  if (navLink) document.querySelector<HTMLDetailsElement>(".nav-more")?.removeAttribute("open");
  if (target.closest("[data-remove-file]")) {
    const input = document.querySelector<HTMLInputElement>("#pdf-file");
    if (input) { input.value = ""; updateFile(input); input.focus(); }
  }
  const cloud = target.closest("#cloud-extract");
  if (cloud) showOperation("Extraction distante en cours…", cloud);
}, true);

for (const type of ["dragover", "dragleave", "drop"] as const) {
  document.addEventListener(type, (event) => {
    const zone = event.target instanceof Element ? event.target.closest<HTMLElement>("[data-drop-zone]") : null;
    if (!zone) return;
    event.preventDefault();
    zone.classList.toggle("dragging", type === "dragover");
    if (type === "drop" && event instanceof DragEvent) {
      const input = zone.querySelector<HTMLInputElement>("#pdf-file");
      if (input && event.dataTransfer?.files.length) {
        input.files = event.dataTransfer.files;
        updateFile(input);
      }
    }
  });
}

document.addEventListener("htmx:beforeRequest", (event) => {
  const detail = (event as CustomEvent).detail as { elt?: Element };
  const form = detail.elt?.closest("form");
  const path = form?.getAttribute("hx-post") || "";
  if (path === "/ui/upload") showOperation("Document en cours de traitement local…", form?.querySelector("[type=submit]"));
  else if (path.includes("approve")) showOperation("Approbation en cours…", form?.querySelector("[type=submit]"));
});
document.addEventListener("htmx:afterRequest", clearOperation);
document.addEventListener("htmx:afterSwap", (event) => {
  updateWorkspace();
  const detail = (event as CustomEvent).detail as { requestConfig?: { path?: string } };
  const path = detail.requestConfig?.path || "";
  const nav = document.querySelectorAll<HTMLAnchorElement>(".topbar nav a");
  if (path.includes("/ui/view/")) {
    nav.forEach((link) => {
      const current = link.getAttribute("hx-get") === path;
      if (current) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
  }
});
if (workspace) new MutationObserver(updateWorkspace).observe(workspace, { childList: true });
const notice = document.querySelector("#notice");
if (notice) new MutationObserver(clearOperation).observe(notice, { childList: true, subtree: true, characterData: true });
updateWorkspace();
