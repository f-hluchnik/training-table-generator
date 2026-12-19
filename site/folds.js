// A link to a fold, or to something inside one, opens it: the browser opens only the folds around a
// target, not a fold that is itself the target (T-53).

function openFoldOfHash() {
  const id = decodeURIComponent(location.hash.slice(1));
  const target = id && document.getElementById(id);
  const fold = target && target.closest("details");
  if (!fold) return;
  fold.open = true;
  target.scrollIntoView();
}

addEventListener("hashchange", openFoldOfHash);
openFoldOfHash();
