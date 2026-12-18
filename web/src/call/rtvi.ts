// Connexion vocale WebRTC vers POST /api/offer (transport SmallWebRTC de Pipecat), sans
// dépendance : même protocole que la page de test de T05 (app/voice/static/index.html) —
// offre SDP sur POST /api/offer, messages RTVI sur le canal de données, « ping » chaque seconde.
import type { ClientEvent, LiveEvent } from "@/api/types";

const RTVI_VERSION = "2.4.0";
const ICE_WAIT_MS = 2000;

export interface RtviHandlers {
  onEvent: (event: LiveEvent) => void;
  onReady?: () => void;
  onClosed?: (reason: string) => void;
  onRemoteStream?: (stream: MediaStream) => void;
}

export interface RtviOptions {
  requestData: Record<string, unknown>;
  inputDeviceId?: string | null;
}

async function waitIceGathering(peer: RTCPeerConnection): Promise<void> {
  if (peer.iceGatheringState === "complete") return;
  await new Promise<void>((resolve) => {
    const check = () => {
      if (peer.iceGatheringState === "complete") resolve();
    };
    peer.addEventListener("icegatheringstatechange", check);
    setTimeout(resolve, ICE_WAIT_MS); // en local, les candidats arrivent vite
  });
}

export class RtviConnection {
  private pc: RTCPeerConnection | null = null;
  private dc: RTCDataChannel | null = null;
  private mic: MediaStream | null = null;
  private ping: ReturnType<typeof setInterval> | null = null;
  private closed = false;

  constructor(private readonly handlers: RtviHandlers) {}

  /** Ouvre le micro, négocie la connexion et attend la réponse SDP. Lève une erreur si échec. */
  async connect(opts: RtviOptions): Promise<void> {
    this.mic = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
        ...(opts.inputDeviceId ? { deviceId: { exact: opts.inputDeviceId } } : {}),
      },
    });
    const pc = new RTCPeerConnection();
    this.pc = pc;
    pc.addTransceiver(this.mic.getAudioTracks()[0], { direction: "sendrecv" });
    pc.ontrack = (e) => this.handlers.onRemoteStream?.(e.streams[0] ?? new MediaStream([e.track]));
    pc.onconnectionstatechange = () => {
      if (pc.connectionState === "failed" || pc.connectionState === "closed") this.close("connexion perdue");
    };
    const dc = pc.createDataChannel("rtvi", { ordered: true });
    this.dc = dc;
    dc.onopen = () => {
      this.ping = setInterval(() => dc.readyState === "open" && dc.send("ping"), 1000);
      this.send("client-ready", { version: RTVI_VERSION, about: { library: "platicame-web" } });
    };
    dc.onmessage = (e: MessageEvent<string>) => this.onMessage(e.data);

    await pc.setLocalDescription(await pc.createOffer());
    await waitIceGathering(pc);
    const local = pc.localDescription;
    if (!local) throw new Error("Pas d'offre SDP locale.");
    const res = await fetch("/api/offer", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sdp: local.sdp, type: local.type, requestData: opts.requestData }),
    });
    if (!res.ok) throw new Error(`/api/offer : ${res.status} ${await res.text()}`);
    await pc.setRemoteDescription((await res.json()) as RTCSessionDescriptionInit);
  }

  private send(type: string, data: unknown): void {
    if (this.dc?.readyState === "open") {
      this.dc.send(JSON.stringify({ label: "rtvi-ai", type, id: crypto.randomUUID(), data }));
    }
  }

  private onMessage(raw: string): void {
    let msg: { label?: string; type?: string; data?: unknown };
    try {
      msg = JSON.parse(raw) as typeof msg;
    } catch {
      return; // « pong » et autres messages non JSON
    }
    if (msg.label !== "rtvi-ai") return;
    if (msg.type === "server-message") this.handlers.onEvent(msg.data as LiveEvent);
    else if (msg.type === "bot-ready") this.handlers.onReady?.();
  }

  /** Envoie un événement de l'interface (help_request, toggle_subtitles, hang_up). */
  sendClient(event: ClientEvent): void {
    const { type, ...d } = event;
    this.send("client-message", { t: type, d });
  }

  setMuted(muted: boolean): void {
    this.mic?.getAudioTracks().forEach((t) => (t.enabled = !muted));
  }

  get micStream(): MediaStream | null {
    return this.mic;
  }

  close(reason = "raccroché"): void {
    if (this.closed) return;
    this.closed = true;
    if (this.ping) clearInterval(this.ping);
    const { dc, pc, mic } = this;
    setTimeout(() => {
      dc?.close();
      pc?.close();
      mic?.getTracks().forEach((t) => t.stop());
    }, 300);
    this.handlers.onClosed?.(reason);
  }
}
