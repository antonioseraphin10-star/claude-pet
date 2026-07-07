// Claude Pet — détecte quand Claude rédige une réponse sur claude.ai.
// Signal "working" tant que ça streame, "done" une fois à la fin.

let lastStreaming = false;

function isStreaming() {
  if (document.querySelector('[data-is-streaming="true"]')) return true;
  const stopButtons = [
    'button[aria-label*="Stop"]',
    'button[aria-label*="stop"]',
    'button[aria-label*="Arrêter"]',
    'button[aria-label*="arrêter"]',
    'button[aria-label*="Interrompre"]'
  ];
  return stopButtons.some((sel) => document.querySelector(sel));
}

function send(state) {
  try {
    chrome.runtime.sendMessage({ state });
  } catch (_e) {
    // extension rechargée : on réessaiera au prochain tick
  }
}

setInterval(() => {
  const streaming = isStreaming();
  if (streaming) {
    send("working"); // rafraîchi toutes les 2 s tant que ça écrit
  } else if (lastStreaming) {
    send("done");    // transition écriture -> terminé
  }
  lastStreaming = streaming;
}, 2000);
