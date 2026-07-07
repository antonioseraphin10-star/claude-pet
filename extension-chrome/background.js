// Claude Pet — relaie les signaux du content script vers la mascotte
// (le service worker n'est pas soumis aux restrictions réseau de la page).

chrome.runtime.onMessage.addListener((msg) => {
  if (!msg || typeof msg.state !== "string") return;
  fetch(
    "http://127.0.0.1:47654/state?src=chrome&state=" +
      encodeURIComponent(msg.state)
  ).catch(() => {
    // mascotte fermée : pas grave
  });
});
