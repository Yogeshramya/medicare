// Web Speech API TTS + Web Audio Chime with Dynamic OS Voice & Tamil Support Check
const VOICE_PREF_KEY = "medicare_selected_voice_uri";

let audioCtx = null;

export function getSelectedVoiceUri() {
  return localStorage.getItem(VOICE_PREF_KEY) || "";
}

export function setSelectedVoiceUri(uri) {
  if (uri) {
    localStorage.setItem(VOICE_PREF_KEY, uri);
  } else {
    localStorage.removeItem(VOICE_PREF_KEY);
  }
}

export function isSpeechSupported() {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

export function getAvailableVoices() {
  if (!isSpeechSupported()) return [];
  return window.speechSynthesis.getVoices() || [];
}

export function getVoiceCapabilities() {
  const voices = getAvailableVoices();
  const englishVoices = voices.filter((v) => v.lang.toLowerCase().startsWith("en"));
  const tamilVoices = voices.filter((v) => v.lang.toLowerCase().startsWith("ta"));
  return {
    supported: isSpeechSupported(),
    totalVoices: voices.length,
    englishAvailable: englishVoices.length > 0,
    tamilAvailable: tamilVoices.length > 0,
    voices,
    englishVoices,
    tamilVoices,
  };
}

export function playReminderChime(volumePercent = 80) {
  try {
    const AudioContextCtor = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextCtor) return false;
    if (!audioCtx) audioCtx = new AudioContextCtor();
    if (audioCtx.state === "suspended") {
      audioCtx.resume().catch(() => {});
    }
    const vol = Math.max(0.02, Math.min(1, volumePercent / 100)) * 0.28;
    const now = audioCtx.currentTime;

    const playTone = (freq, startOffset, duration) => {
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, now + startOffset);
      gain.gain.setValueAtTime(0.001, now + startOffset);
      gain.gain.exponentialRampToValueAtTime(vol, now + startOffset + 0.04);
      gain.gain.exponentialRampToValueAtTime(0.001, now + startOffset + duration);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start(now + startOffset);
      osc.stop(now + startOffset + duration + 0.02);
    };

    playTone(587.33, 0, 0.25);     // D5
    playTone(880.0, 0.24, 0.35);    // A5
    playTone(1174.66, 0.52, 0.45);  // D6
    return true;
  } catch (_) {
    return false;
  }
}

export function buildReminderMessage(dose, lang = "en", tamilAvailable = false) {
  const patient = dose.patient_name || "Patient";
  const med = dose.medicine_name || "your medicine";
  const dosage = dose.dosage || "";
  const instructions = dose.instructions || "As prescribed";

  if (lang === "ta" && tamilAvailable) {
    return `${patient} அவர்களுக்கு மருந்து நினைவூட்டல். உங்கள் ${med}, அளவு ${dosage}, எடுத்துக்கொள்ள வேண்டிய நேரம். வழிமுறை: ${instructions}.`;
  }
  return `Medication reminder for ${patient}. Your scheduled ${med}, ${dosage}, is due. Please follow your prescribed instructions: ${instructions}.`;
}

export function speakReminder(text, settings = {}, preferredLang = "en") {
  const volume = settings.volume ?? 80;
  const rate = settings.speech_rate ?? 0.9;
  const soundEnabled = settings.sound_enabled !== false;
  const voiceEnabled = settings.voice_enabled !== false;

  if (soundEnabled) {
    playReminderChime(volume);
  }

  if (!voiceEnabled || !isSpeechSupported()) {
    return { spoke: false, fallbackSoundPlayed: soundEnabled, reason: "Voice disabled or engine unavailable" };
  }

  const caps = getVoiceCapabilities();
  const voices = caps.voices;
  let chosenVoice = null;
  const savedUri = getSelectedVoiceUri();

  if (savedUri) {
    chosenVoice = voices.find((v) => v.voiceURI === savedUri) || null;
  }

  // Respect Tamil preference only when a real Tamil voice is installed
  if (!chosenVoice && preferredLang === "ta") {
    if (caps.tamilAvailable) {
      chosenVoice = caps.tamilVoices[0];
    } else {
      // Fallback to English voice cleanly when Tamil voice is not installed
      chosenVoice = caps.englishVoices[0] || voices[0] || null;
    }
  }

  if (!chosenVoice) {
    chosenVoice = caps.englishVoices[0] || voices[0] || null;
  }

  try {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    if (chosenVoice) {
      utterance.voice = chosenVoice;
      utterance.lang = chosenVoice.lang;
    } else {
      utterance.lang = "en-US";
    }
    utterance.volume = Math.max(0, Math.min(1, volume / 100));
    utterance.rate = Math.max(0.5, Math.min(2.0, rate));
    window.speechSynthesis.speak(utterance);
    return { spoke: true, voiceName: chosenVoice?.name || "System default", tamilUsed: Boolean(chosenVoice?.lang?.toLowerCase().startsWith("ta")) };
  } catch (_) {
    return { spoke: false, fallbackSoundPlayed: soundEnabled, reason: "Speech synthesis blocked or unavailable" };
  }
}
