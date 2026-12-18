// Fermeture pendant la négociation : rien ne doit rester ouvert (micro, connexion) ni partir vers /api/offer.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RtviClosedError, RtviConnection } from "./rtvi";

function deferred<T>() {
  let resolve!: (v: T) => void;
  const promise = new Promise<T>((r) => (resolve = r));
  return { promise, resolve };
}

function fakeMic() {
  const track = { stop: vi.fn(), enabled: true, kind: "audio" };
  const stream = { getTracks: () => [track], getAudioTracks: () => [track] } as unknown as MediaStream;
  return { stream, track };
}

const pcs: FakePeer[] = [];
let offerGate: ReturnType<typeof deferred<RTCSessionDescriptionInit>> | null = null;

class FakePeer {
  iceGatheringState = "complete";
  connectionState = "new";
  localDescription: RTCSessionDescriptionInit | null = null;
  ontrack: unknown = null;
  onconnectionstatechange: unknown = null;
  close = vi.fn();
  constructor() {
    pcs.push(this);
  }
  addTransceiver() {}
  addEventListener() {}
  createDataChannel() {
    return { close: vi.fn(), readyState: "connecting", send: vi.fn() };
  }
  createOffer() {
    return offerGate ? offerGate.promise : Promise.resolve({ type: "offer", sdp: "v=0" });
  }
  setLocalDescription(d: RTCSessionDescriptionInit) {
    this.localDescription = d;
    return Promise.resolve();
  }
  setRemoteDescription() {
    return Promise.resolve();
  }
}

const fetchMock = vi.fn();

beforeEach(() => {
  pcs.length = 0;
  offerGate = null;
  fetchMock.mockReset();
  fetchMock.mockResolvedValue(new Response(JSON.stringify({ type: "answer", sdp: "v=0" })));
  vi.stubGlobal("RTCPeerConnection", FakePeer);
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("RtviConnection.connect puis close()", () => {
  it("close() pendant l'ouverture du micro : le micro est arrêté, aucune connexion, aucun POST /api/offer", async () => {
    const gate = deferred<MediaStream>();
    const { stream, track } = fakeMic();
    vi.stubGlobal("navigator", { mediaDevices: { getUserMedia: () => gate.promise } });
    const c = new RtviConnection({ onEvent: () => undefined });
    const pending = c.connect({ requestData: {} });
    c.close("abandon");
    gate.resolve(stream);
    await expect(pending).rejects.toBeInstanceOf(RtviClosedError);
    expect(track.stop).toHaveBeenCalled();
    expect(pcs).toHaveLength(0);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("close() pendant la création de l'offre : la connexion et le micro fourni sont libérés, aucun POST", async () => {
    offerGate = deferred<RTCSessionDescriptionInit>();
    const { stream, track } = fakeMic();
    const c = new RtviConnection({ onEvent: () => undefined });
    const pending = c.connect({ requestData: {}, mic: stream });
    await Promise.resolve();
    c.close("abandon");
    offerGate.resolve({ type: "offer", sdp: "v=0" });
    await expect(pending).rejects.toBeInstanceOf(RtviClosedError);
    expect(pcs).toHaveLength(1);
    expect(pcs[0].close).toHaveBeenCalled();
    expect(track.stop).toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("close() avant connect() : le micro fourni est arrêté et rien n'est ouvert", async () => {
    const { stream, track } = fakeMic();
    const c = new RtviConnection({ onEvent: () => undefined });
    c.close("abandon");
    await expect(c.connect({ requestData: {}, mic: stream })).rejects.toBeInstanceOf(RtviClosedError);
    expect(track.stop).toHaveBeenCalled();
    expect(pcs).toHaveLength(0);
  });

  it("sans fermeture : négocie jusqu'au bout et envoie l'offre avec requestData", async () => {
    const { stream } = fakeMic();
    const c = new RtviConnection({ onEvent: () => undefined });
    await c.connect({ requestData: { sessionId: "s1" }, mic: stream });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const body = JSON.parse((fetchMock.mock.calls[0][1] as RequestInit).body as string) as { requestData: { sessionId: string } };
    expect(body.requestData.sessionId).toBe("s1");
  });
});
