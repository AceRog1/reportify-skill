(() => {
  const names = { auto: "auto", light: "light", dark: "dark", claro: "light", oscuro: "dark" };
  const fromUrl = (location.search + location.hash).match(/(?:theme|tema)=(\w+)/);
  let saved = null;
  try { saved = localStorage.getItem("reportify-theme"); } catch (e) {}
  const known = name => (Object.hasOwn(names, name) ? names[name] : null);
  const choice = known(fromUrl && fromUrl[1]) || known(saved) || "auto";
  const root = document.documentElement;
  root.dataset.choice = choice;
  if (choice !== "auto") root.dataset.theme = choice;
})();
