"""Generation OpenRouter bornee, sans modifier la recherche documentaire."""
from __future__ import annotations

import logging
import math
import os

log = logging.getLogger("mizan.generation")

DEFAULT_PRIMARY = "google/gemma-4-26b-a4b-it:free"
DEFAULT_FALLBACK = "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free"


class InvalidCompletion(RuntimeError):
    """Unusable completion, safe to report without provider response body."""


def _configured_model(name: str, default: str) -> str:
    value = os.getenv(name, "").strip()
    # Une ancienne configuration du routeur gratuit ne doit pas annuler
    # le choix explicite d'un modele.
    return default if value in ("", "openrouter/free") else value


def create_completion(client, **kwargs):
    """Retourne une completion exploitable, ou leve une erreur apres 2 essais.

    L'appelant garde son prompt, ses citations, son contexte et son contrat API.
    Le SDK ne fait pas de tentatives supplementaires en interne.
    """
    primary = _configured_model("OPENROUTER_MODEL", DEFAULT_PRIMARY)
    fallback = _configured_model("OPENROUTER_FALLBACK_MODEL", DEFAULT_FALLBACK)
    models = list(dict.fromkeys([primary, fallback]))

    timeout = float(os.getenv("OPENROUTER_TIMEOUT_SECONDS", "60"))
    if not math.isfinite(timeout) or not 1 <= timeout <= 75:
        raise ValueError("OPENROUTER_TIMEOUT_SECONDS doit etre entre 1 et 75.")

    # Le modele fixe par rag.py est remplace; le reste de l'appel est preserve.
    params = dict(kwargs)
    params.pop("model", None)
    params.pop("timeout", None)
    if params.get("stream"):
        raise ValueError("Le routeur de secours exige une completion non streamee.")
    # Les erreurs temporaires, les sorties vides et les sorties tronquees
    # passent au modele de secours, sans relancer la recherche ni changer le prompt.
    errors = []
    request_client = client.with_options(max_retries=0, timeout=timeout)

    for number, model in enumerate(models, start=1):
        log.info("Mizan: tentative %s/%s - %s", number, len(models), model)
        try:
            response = request_client.chat.completions.create(
                model=model, **params
            )
            choices = getattr(response, "choices", None) or []
            if not choices:
                raise InvalidCompletion("aucun choix dans la completion")
            choice = choices[0]
            content = getattr(getattr(choice, "message", None), "content", None)
            finish = getattr(choice, "finish_reason", None)
            if not isinstance(content, str) or not content.strip():
                raise InvalidCompletion(f"reponse vide (finish_reason={finish})")
            if finish != "stop":
                raise InvalidCompletion(f"completion non terminee (finish_reason={finish})")
            log.info("Mizan: reponse obtenue via %s", getattr(response, "model", model))
            return response
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            # Une cle invalide ne sera pas corrigee en changeant de modele.
            # Ne pas imprimer les prompts, la cle ni les reponses du fournisseur.
            if status == 401:
                log.error("Mizan: authentification OpenRouter refusee.")
                raise RuntimeError("Authentification OpenRouter refusee (HTTP 401).") from None
            # Les erreurs internes generees ci-dessus contiennent uniquement
            # un diagnostic court; les autres exceptions ne sont pas reproduites.
            detail = str(exc) if isinstance(exc, InvalidCompletion) else type(exc).__name__
            if status is not None:
                detail += f" (HTTP {status})"
            errors.append(f"{model}: {detail}")
            log.warning("Mizan: echec du modele %s (%s)", model, detail)

    raise RuntimeError(
        f"Generation indisponible apres {len(models)} tentative(s). "
        + " | ".join(errors)
    )
