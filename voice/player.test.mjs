import test from "node:test";
import assert from "node:assert/strict";
import {voiceEngine} from "./player.mjs";

test("Opus fallback, sidechain and release after overlapping clips", async () => {
  globalThis.document = {baseURI: "https://example.invalid/"};
  globalThis.fetch = async url => new Response(url.pathname.endsWith(".json")
    ? JSON.stringify({clips:[{id:"go",ogg:"go.ogg",wav:"go.wav"}]})
    : url.pathname, {status:url.pathname.endsWith(".ogg") ? 404 : 200});
  const nodes = [], gains = [];
  const ctx = {
    createGain: () => ({connect(){},gain:{setTargetAtTime:v=>gains.push(v)}}),
    createAnalyser: () => ({connect(){},getFloatTimeDomainData:a=>a.fill(.2)}),
    createBufferSource() {
      const node = {connect(){},start(){},disconnect(){}};
      nodes.push(node);
      return node;
    },
    resume(){}, decodeAudioData:data=>new TextDecoder().decode(data)
  };
  const engine = await voiceEngine(ctx,"pack/voice-manifest.json");
  await assert.rejects(engine.play("unknown"));
  await Promise.all([engine.play("go"),engine.play("go")]);
  try {
    await new Promise(resolve=>setTimeout(resolve,50));
    assert.equal(nodes[0].buffer,"/pack/go.wav");
    nodes[0].onended();
    assert.equal(gains.at(-1),.25);
  } finally {
    nodes[1].onended();
  }
  assert.equal(gains.at(-1),1);
});
