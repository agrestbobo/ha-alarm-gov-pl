// Kliknięcie nazwy integracji w menu bocznym albo powiadomienia, gdy jej strona jest już otwarta.
// Home Assistant nie tworzy jej wtedy od nowa, więc strona sama wraca na początek.
// Ten sam plik jest w trzech integracjach. run(to, co po # w adresie), wynik wyłącza nasłuch
export const onAgain = (run) => {
  const path = location.pathname;
  const heard = () => {
    if (location.pathname !== path) return;
    let part = "";
    try { part = decodeURIComponent(location.hash.slice(1)); } catch (err) { /* cudzy adres */ }
    run(part);
  };
  window.addEventListener("location-changed", heard);
  return () => window.removeEventListener("location-changed", heard);
};
