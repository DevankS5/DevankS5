# Devank Srivastava

I build LLM agent systems that run in production against untrusted users — and I'm now working on the security layer underneath them.

Third-year B.Tech Computer Science (AI) at Galgotias University, India. Graduating 2028.

**What I'm doing**

- **Forward Deployed Engineer Intern @ Orygin AI** — Forward Deployed Engineer Intern @ Orygin AI — I built the outbound voice agent end to end: a LiveKit Agents worker running Gemini Live speech-to-speech, dialing real phone numbers over a SIP trunk, FastAPI + MongoDB behind it, and a campaign scheduler that runs up to 10 calls concurrently. Most of the work was latency and turn-taking — starting the model session while the phone is still ringing so there's no dead air on pickup, and retuning server-side VAD so the agent stops interrupting people. Telephony sits behind one interface, so swapping Twilio for an Indian provider (Vobiz, WhatsApp confirmations instead of SMS) was a one-line change. Strangers pick up the phone and talk to it, which is most of what I've learned from it..
- **A2A agent mesh** — five agents on Google's Agent-to-Agent protocol v1.0: orchestrator control plane, a dedicated adversarial-critic agent, circuit breaker, health monitor. I built an oversight layer before I knew "AI control" was a field.
- **AI security** — model backdoors, data poisoning, and control protocols for agents you can't fully trust.

**Recent**

[**Sleeper-Agents-Replication**](https://github.com/DevankS5/Sleeper-Agents-Replication) — scaled-down replication of Anthropic's *Sleeper Agents*. Two-stage LoRA SFT on Qwen2.5-0.5B: a 10%-data-poisoned backdoor fired **86%** of the time, then clean fine-tuning cut it to **8%**. I pre-registered ≥60% persistence before training stage two, and published the miss.

**ML** PyTorch · Hugging Face `transformers` / `trl` / `peft` · LoRA fine-tuning · LangGraph · Google A2A

**Backend & infra** Python · FastAPI · Docker · Traefik · Postgres · Redis · CI/CD · Linux

**Frontend** TypeScript · Next.js · React · Flutter

**Also** C++ · Swift

<!---
DevankS5/DevankS5 is a ✨ special ✨ repository because its `README.md` (this file) appears on your GitHub profile.
You can click the Preview link to take a look at your changes.
--->
