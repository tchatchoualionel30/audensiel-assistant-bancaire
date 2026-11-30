"use strict";

const selection = (value) => document.querySelector(value);
const number = new Intl.NumberFormat("fr-FR");
const questionAdresse = "Quels documents faut-il pour modifier mon adresse ?";
let evaluation;

function elt(tag, classe, contenu) {
  const element = document.createElement(tag);
  if (classe) element.className = classe;
  if (contenu) element.textContent = contenu;
  return element;
}

async function api(url, data) {
  const options = data === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data)
  };
  const response = await fetch(url, options);
  const resultat = await response.json();
  if (!response.ok) throw new Error(resultat.erreur || "La requête a échoué.");
  return resultat;
}

function dateFr(iso) {
  return iso.split("-").reverse().join("/");
}

function ligne(values) {
  const tr = elt("tr");
  values.forEach((value) => {
    const td = elt("td");
    if (value instanceof HTMLElement) td.append(value);
    else td.textContent = value;
    tr.append(td);
  });
  return tr;
}

async function actualiser() {
  const etat = await api("/api/etat");
  document.querySelectorAll("[data-stat]").forEach((item) => {
    item.textContent = number.format(etat[item.dataset.stat]);
  });
  const scope = selection("#scope");
  const selected = scope.value;
  scope.replaceChildren(...etat.scopes.map((value) => {
    const option = elt("option", "", value === "RESEAU" ? "Réseau" : "Agence " + value);
    option.value = value;
    return option;
  }));
  if (etat.scopes.includes(selected)) scope.value = selected;
  if (etat.adresse) {
    selection("#edition-active").textContent = "v" + etat.adresse.version + " en vigueur";
    selection("#version-text").textContent = etat.adresse.texte + " · Effet le " + dateFr(etat.adresse.date_effet);
  }
  selection("#imports").replaceChildren(...etat.imports.map((item) => ligne([
    item.fichier, number.format(item.ajoutees), number.format(item.passages), number.format(item.ignorees)
  ])));
  document.documentElement.dataset.ready = "true";
}

function passage(source, scope) {
  const carte = elt("article", "source");
  const title = elt("div", "source-title");
  title.append(elt("strong", "", source.section), elt("code", "", source.reference + " · v" + source.version));
  const detail = elt("details");
  detail.append(elt("summary", "", "Détails de la source"),
    elt("p", "", source.procedure + " · Date d’effet " + dateFr(source.date_effet) +
      " · " + (scope === "RESEAU" ? "Réseau" : "Agence " + scope)));
  carte.append(title, elt("blockquote", "", source.texte), detail);
  return carte;
}

function renderReponse(resultat) {
  const root = selection("#response");
  const sourcee = resultat.decision === "sourcee";
  root.dataset.decision = resultat.decision;
  const heading = elt("div", "response-header");
  const groupe = elt("div");
  groupe.append(elt("div", "eyebrow", "RÉSULTAT DE LA RECHERCHE"),
    elt("h2", "", sourcee ? "Passage applicable" : "Aucune réponse sourcée"));
  heading.append(groupe, elt("span", "pill " + (sourcee ? "green" : "amber"),
    sourcee ? (resultat.sources.length === 1 ? "1 source" : resultat.sources.length + " sources") : "Abstention"));
  root.replaceChildren(heading);
  if (sourcee) {
    const sources = elt("div", "sources");
    sources.append(...resultat.sources.map((row) => passage(row, resultat.scope)));
    root.append(elt("p", "", resultat.introduction), sources);
  } else {
    const alert = elt("div", "alert");
    alert.append(elt("strong", "", "Information indisponible"),
      elt("p", "", resultat.motif));
    root.append(alert);
  }
  root.append(elt("p", "meta", "Consultation au " + dateFr(resultat.arrete) + " · " +
    number.format(resultat.duree_ms) + " ms côté serveur"));
}

async function demander(event) {
  if (event) event.preventDefault();
  const form = selection("#question-form");
  if (!form.reportValidity()) return;
  const bouton = selection("#ask-button");
  bouton.disabled = true;
  try {
    const resultat = await api("/api/question", {
      question: selection("#question").value, scope: selection("#scope").value, arrete: selection("#arrete").value
    });
    renderReponse(resultat);
  } catch (error) {
    selection("#response").replaceChildren(elt("h2", "", "Recherche impossible"), elt("p", "", error.message));
  } finally {
    bouton.disabled = false;
  }
}

function lignesEvaluation() {
  if (!evaluation) return;
  const choix = selection("#categorie").value;
  const tests = evaluation.cas.filter((test) => !choix || choix === test.categorie);
  selection("#evaluation-lignes").replaceChildren(...tests.map((test) => ligne([
    test.nom, test.observe, elt("span", "pill " + (test.ok ? "green" : "amber"), test.ok ? "Réussi" : "Échec")
  ])));
}

async function afficherEvaluation() {
  if (evaluation) return;
  evaluation = await api("/api/evaluation");
  selection("#evaluation-total").textContent = evaluation.reussis + " / " + evaluation.total + " réussis";
  const categories = [...new Set(evaluation.cas.map((cas) => cas.categorie))];
  selection("#evaluation-cards").replaceChildren(...categories.map((categorie) => {
    const tests = evaluation.cas.filter((test) => test.categorie === categorie);
    const carte = elt("article", "panel score");
    carte.append(elt("strong", "", tests.filter((test) => test.ok).length + " / " + tests.length),
      elt("span", "", categorie));
    const option = elt("option", "", categorie);
    option.value = categorie;
    selection("#categorie").append(option);
    return carte;
  }));
  lignesEvaluation();
}

function vue(nom) {
  ["assistant", "versions", "evaluation"].forEach((view) => {
    selection("#view-" + view).hidden = view !== nom;
  });
  document.querySelectorAll(".nav-link").forEach((item) => {
    if (item.dataset.view === nom) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  });
  if (nom === "evaluation") {
    afficherEvaluation().catch((error) => { selection("#evaluation-total").textContent = error.message; });
  }
}

document.querySelectorAll("[data-view]").forEach((button) => button.addEventListener("click", () => vue(button.dataset.view)));
document.querySelectorAll("[data-example]").forEach((button) => button.addEventListener("click", () => {
  selection("#question").value = button.dataset.example;
  demander();
}));
selection("#question-form").addEventListener("submit", demander);
selection("#categorie").addEventListener("change", lignesEvaluation);
selection("#retour-question").addEventListener("click", () => {
  vue("assistant");
  selection("#question").value = questionAdresse;
  selection("#scope").value = "RESEAU";
  selection("#arrete").value = "2026-12-01";
  demander();
});
selection("#import-button").addEventListener("click", async () => {
  const bouton = selection("#import-button");
  const message = selection("#import-result");
  bouton.disabled = true;
  try {
    const lot = await api("/api/import-demo", {});
    await actualiser();
    message.textContent = lot.ajoutees + " version ajoutée · " + lot.passages + " passages indexés · " +
      lot.ignorees + " version ignorée.";
  } catch (error) {
    message.textContent = error.message;
  } finally {
    bouton.disabled = false;
  }
});
actualiser().catch((error) => { selection("#response").replaceChildren(elt("h2", "", error.message)); });
