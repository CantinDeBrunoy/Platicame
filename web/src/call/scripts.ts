// Scénarios du simulateur d'appel : un faux appel d'environ 2 minutes et un faux examen.
// Profe parle en espagnol d'Amérique latine (Mexique), l'apprenante est Camille (B1).
import type { ErrorItem, ExamSectionId } from "@/api/types";

export type ScriptStep =
  | { kind: "teacher"; text: string; latencyMs?: number }
  | { kind: "user"; text: string; pauseAfterWord?: number; pauseMs?: number }
  | { kind: "correction"; error: Omit<ErrorItem, "turnIndex">; delayMs?: number }
  | { kind: "section"; section: ExamSectionId; remainingSec: number }
  | { kind: "wait"; ms: number }
  | { kind: "end" };

export const CALL_SCRIPT: ScriptStep[] = [
  { kind: "teacher", text: "¡Hola, Camille! ¿Qué onda? ¿Cómo te fue en Oaxaca?", latencyMs: 210 },
  { kind: "user", text: "Hola, Profe. Muy bien, fue un viaje increíble." },
  { kind: "teacher", text: "¡Qué padre! Cuéntame, ¿qué hiciste el sábado?", latencyMs: 182 },
  { kind: "user", text: "He visitado Monte Albán el sábado con mis amigos.", pauseAfterWord: 3, pauseMs: 2200 },
  {
    kind: "correction",
    error: {
      id: "sim-e1",
      original: "He visitado",
      correction: "Visité",
      explanationFr: "Moment daté et terminé : passé simple.",
      category: "preterito_perfecto",
      severity: 2,
    },
  },
  { kind: "teacher", text: "¡Ah, visitaste Monte Albán! ¿Y cómo te sientes hoy después del viaje?", latencyMs: 236 },
  { kind: "user", text: "Soy muy cansado ahora, pero fue increíble." },
  {
    kind: "correction",
    error: {
      id: "sim-e2",
      original: "Soy muy cansado",
      correction: "Estoy muy cansado",
      explanationFr: "La fatigue est un état passager : estar.",
      category: "ser_estar",
      severity: 2,
    },
  },
  { kind: "teacher", text: "¡Ah, estás cansado! Me imagino. ¿Qué fue lo que más te gustó, la comida o el centro histórico?", latencyMs: 174 },
  { kind: "user", text: "Me gustó mucho la comida… eh… el mole negro y los chapulines.", pauseAfterWord: 5, pauseMs: 2600 },
  { kind: "teacher", text: "¡El mole negro es una maravilla! ¿Y tus amigos querían probar los chapulines?", latencyMs: 198 },
  { kind: "user", text: "No, quería que mis amigos vienen al mercado, pero no querían." },
  {
    kind: "correction",
    error: {
      id: "sim-e3",
      original: "vienen",
      correction: "vinieran",
      explanationFr: "Après querer que au passé : subjonctif imparfait.",
      category: "subjuntivo",
      severity: 3,
    },
  },
  { kind: "teacher", text: "Querías que vinieran… ¡y ellos preferían dormir! ¿Piensas volver a México pronto?", latencyMs: 205 },
  { kind: "user", text: "Sí, ojalá que pueda volver en marzo con mi hermana." },
  { kind: "teacher", text: "¡Muy bien ese «ojalá que pueda»! Perfecto, Camille. ¿Con quién te gustaría platicar allá?", latencyMs: 190 },
];

export const HELP_TEXT = "Te ayudo en francés : je t'ai demandé ce que tu as préféré. Tu peux répondre « Lo que más me gustó fue… ». ¡Tú puedes!";

export const EXAM_SCRIPT: ScriptStep[] = [
  { kind: "section", section: "charla", remainingSec: 240 },
  { kind: "teacher", text: "Bienvenida al examen, Camille. Para empezar, preséntate: ¿quién eres y a qué te dedicas?", latencyMs: 220 },
  { kind: "user", text: "Me llamo Camille, soy francesa y trabajo en una biblioteca en Lyon." },
  { kind: "teacher", text: "Muy bien. ¿Y qué hiciste el fin de semana pasado?", latencyMs: 190 },
  { kind: "user", text: "Fui al cine con una amiga y después cenamos tacos." },
  { kind: "section", section: "comprension", remainingSec: 240 },
  {
    kind: "teacher",
    text: "Ahora vas a escuchar un mensaje de voz de una amiga de Medellín. «¡Hola, parce! Te espero el viernes a las siete en el parque Lleras, llevo las entradas.»",
    latencyMs: 240,
  },
  { kind: "teacher", text: "¿A qué hora y dónde es la cita?", latencyMs: 160 },
  { kind: "user", text: "El viernes a las siete, en el parque Lleras.", pauseAfterWord: 2, pauseMs: 2000 },
  { kind: "section", section: "gramatica", remainingSec: 240 },
  { kind: "teacher", text: "Transforma la frase en pasado: «Mañana voy al mercado y compro fruta».", latencyMs: 200 },
  { kind: "user", text: "Ayer fui al mercado y compré fruta." },
  { kind: "section", section: "rol", remainingSec: 240 },
  { kind: "teacher", text: "Imagina que llamas a un hostal en Cusco. Buenas tardes, hostal San Blas, ¿en qué le puedo ayudar?", latencyMs: 210 },
  { kind: "user", text: "Buenas tardes, quisiera reservar una habitación para dos noches, por favor." },
  { kind: "section", section: "opinion", remainingSec: 240 },
  { kind: "teacher", text: "Última parte: ¿qué opinas del teletrabajo? ¿Es una buena idea?", latencyMs: 230 },
  { kind: "user", text: "Creo que es una buena idea, sin embargo es importante que veamos a los colegas." },
  { kind: "teacher", text: "Gracias, Camille. Terminamos el examen. ¡Lo hiciste muy bien!", latencyMs: 180 },
  { kind: "wait", ms: 1500 },
  { kind: "end" },
];
