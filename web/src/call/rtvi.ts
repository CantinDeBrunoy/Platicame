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
  /** Micro déjà ouvert par l'appelant : la connexion le prend en charge et l'arrêtera. */
  mic?: MediaStream;
}

/** Raison passée à onClosed quand la connexion tombe sans qu'on l'ait fermée. */
export const CONNECTION_LOST = "connexion perdue";

/** Levée par connect() quand close() a été appelé pendant la négociation. */
export class RtviClosedError extends Error {
  constructor() {
    super("Connexion fermée pendant son ouverture.");
    this.name = "RtviClosedError";
  }
}

/** Ouvre le micro avec les traitements utiles à la voix. */
export function openMicrophone(inputDeviceId?: string | null): Promise<MediaStream> {
  return navigator.mediaDevices.getUserMedia({
    audio: {
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
      ...(inputDeviceId ? { deviceId: { exact: inputDeviceId } } : {}),
    },
  });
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

  /**
   * Ouvre le micro (sauf s'il est fourni), négocie la connexion et attend la réponse SDP.
   * Lève une erreur si échec, ou RtviClosedError si close() est appelé entre-temps : tout ce
   * qui a été ouvert ici (micro, connexion) est alors libéré, et rien de plus n'est envoyé.
   */
  async connect(opts: RtviOptions): Promise<void> {
    if (opts.mic) this.mic = opts.mic;
    this.abortIfClosed();
    if (!this.mic) this.mic = await openMicrophone(opts.inputDeviceId);
    this.abortIfClosed();

    const pc = new RTCPeerConnection();
    this.pc = pc;
    pc.addTransceiver(this.mic.getAudioTracks()[0], { direction: "sendrecv" });
    pc.ontrack = (e) => this.handlers.onRemoteStream?.(e.streams[0] ?? new MediaStream([e.track]));
    pc.onconnectionstatechange = () => {
      if (pc.connectionState === "failed" || pc.connectionState === "closed") this.close(CONNECTION_LOST);
    };
    const dc = pc.createDataChannel("rtvi", { ordered: true });
    this.dc = dc;
    dc.onopen = () => {
      if (this.closed) return;
      this.ping = setInterval(() => dc.readyState === "open" && dc.send("ping"), 1000);
      this.send("client-ready", { version: RTVI_VERSION, about: { library: "platicame-web" } });
    };
    dc.onmessage = (e: MessageEvent<string>) => this.onMessage(e.data);

    const offer = await pc.createOffer();
    this.abortIfClosed();
    await pc.setLocalDescription(offer);
    this.abortIfClosed();
    await waitIceGathering(pc);
    this.abortIfClosed();
    const local = pc.localDescription;
    if (!local) throw new Error("Pas d'offre SDP locale.");
    const res = await fetch("/api/offer", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sdp: local.sdp, type: local.type, requestData: opts.requestData }),
    });
    this.abortIfClosed();
    if (!res.ok) throw new Error(`/api/offer : ${res.status} ${await res.text()}`);
    const answer = (await res.json()) as RTCSessionDescriptionInit;
    this.abortIfClosed();
    await pc.setRemoteDescription(answer);
    this.abortIfClosed();
  }

  /** Après chaque attente : si close() est passé entre-temps, libère tout de suite et abandonne. */
  private abortIfClosed(): void {
    if (!this.closed) return;
    this.release();
    throw new RtviClosedError();
  }

  /** Libère le canal, la connexion et le micro (plusieurs appels sans effet de bord). */
  private release(): void {
    if (this.ping) clearInterval(this.ping);
    this.ping = null;
    this.dc?.close();
    this.pc?.close();
    this.mic?.getTracks().forEach((t) => t.stop());
  }

  private send(type: string, data: unknown): void {
    if (this.dc?.readyState === "open") {
      this.dc.send(JSON.stringify({ label: "rtvi-ai", type, id: crypto.randomUUID(), data }));
    }
  }

  private onMessage(raw: string): void {
    if (this.closed) return;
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
    this.ping = null;
    // Court délai pour laisser partir un dernier message (hang_up) avant de couper.
    setTimeout(() => this.release(), 300);
    this.handlers.onClosed?.(reason);
  }
}
