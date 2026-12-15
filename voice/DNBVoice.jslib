mergeInto(LibraryManager.library, {
  DNBPlay: function (ptr) {
    if (window.dnbVoice) window.dnbVoice.play(UTF8ToString(ptr)).catch(console.error);
    else console.warn("DNB voice engine is not initialized");
  }
});
