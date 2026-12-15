// Connect the existing menu source only to musicInput, once per AudioContext.
export async function voiceEngine(context, manifestURL) {
  const url = new URL(manifestURL, document.baseURI);
  async function get(path) {
    const response = await fetch(new URL(path, url));
    if (!response.ok) throw Error(`Voice asset HTTP ${response.status}`);
    return response;
  }
  const {clips} = await (await get(url)).json();
  const musicInput = context.createGain();
  musicInput.connect(context.destination);
  const voice = context.createAnalyser();
  voice.fftSize = 1024;
  voice.connect(context.destination);
  const samples = new Float32Array(voice.fftSize);
  let timer, active = 0;
  function detect() {
    voice.getFloatTimeDomainData(samples);
    const loud = samples.reduce((sum, x) => sum + x*x, 0) / samples.length > 0.0001;
    musicInput.gain.setTargetAtTime(loud ? 0.25 : 1, context.currentTime, loud ? 0.015 : 0.22);
  }
  async function play(id) {
    const clip = clips.find(item => item.id === id);
    if (!clip) throw Error(`Unknown voice id ${id}`);
    await context.resume();
    const decode = async path => context.decodeAudioData(await (await get(path)).arrayBuffer());
    const source = context.createBufferSource();
    source.buffer = await decode(clip.ogg).catch(() => decode(clip.wav));
    source.connect(voice);
    source.onended = () => {
      source.disconnect();
      if (--active === 0) {
        clearInterval(timer);
        musicInput.gain.setTargetAtTime(1, context.currentTime, 0.22);
      }
    };
    source.start();
    if (++active === 1) timer = setInterval(detect, 16);
  }
  return {musicInput, play};
}
