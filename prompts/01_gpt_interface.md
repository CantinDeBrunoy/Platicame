# Cahier des charges de l'interface de « Platícame »

> Depuis le 2026-12-18, le front est codé par une session Claude (tâche T07) d'après ce document et les maquettes de `design/`. GPT ne fait plus que proposer des maquettes : voir `06_gpt_maquettes.md`. Le texte ci-dessous, écrit à l'origine pour GPT, reste la spécification.

> Copie tout ce qui est sous la ligne dans GPT. Si GPT coupe sa réponse, dis-lui « continue » ou demande-lui un écran à la fois (« fais maintenant l'écran 4 »).

---

Tu es un développeur front-end senior et un designer produit. Tu vas construire l'interface complète d'une application web appelée **Platícame** (« raconte-moi » en espagnol du Mexique) : un professeur d'espagnol par IA qui tourne **en local** sur mon PC. Dans l'application, le professeur s'appelle **Profe**. L'application est **orientée Amérique latine** : l'espagnol enseigné, les accents, les personnages et les situations sont latino-américains (Mexique, Colombie, Argentine, Chili, Pérou…), pas espagnols. L'apprentissage se fait par **appels vocaux mains libres** avec l'IA, comme un vrai coup de téléphone (pas de push-to-talk). L'application a une vraie logique de **professeur** : examen de départ, notes, bulletin, examens de passage de niveau.

Le backend (Python/FastAPI + Pipecat pour la voix) est développé à part. **Ton travail est uniquement l'interface**, branchée sur le contrat d'API ci-dessous, avec une **couche de données simulées (mocks)** pour qu'elle fonctionne entièrement sans backend.

## Stack imposée
- React 18 + TypeScript + Vite
- Tailwind CSS + shadcn/ui
- Recharts pour les graphiques
- React Router
- Client voix : `@pipecat-ai/client-js` + `@pipecat-ai/client-react` avec le transport `SmallWebRTCTransport` (connexion sur `POST /api/offer`)
- Un fichier `src/api/client.ts` qui centralise tous les appels, avec un interrupteur `USE_MOCKS=true` dans `.env`. Les mocks sont dans `src/api/mocks/`.
- Pour l'appel en mode mock : simuler les événements temps réel (sous-titres, corrections, états) avec des timers, pour que je puisse voir l'écran d'appel vivre.

## Langue et ton
- Toute l'interface est **en français** (menus, boutons, explications).
- Ce qui vient du prof (phrases, transcriptions, exemples) est **en espagnol**.
- Ton : chaleureux, motivant, un peu « école », mais adulte. Pas infantilisant.

## Direction artistique
- Ambiance « appel avec un vrai prof » : sobre, moderne, chaleureux. Inspirations : FaceTime / WhatsApp call pour l'écran d'appel, un bulletin scolaire moderne pour les notes.
- Palette chaude inspirée de l'Amérique latine, mais sobre (pas de cliché sombrero ou piñata) : terracotta, sable, vert agave, avec un accent jaune maïs ou turquoise. Mode sombre disponible.
- Niveaux CECR avec un code couleur cohérent partout : A1, A2, B1, B2, C1, C2.
- Notes sur 20 avec couleurs : < 8 rouge, 8–11.9 orange, 12–15.9 vert, ≥ 16 vert foncé + petite étoile.
- Responsive (desktop d'abord, mais utilisable sur téléphone en Wi-Fi local).

## Écrans à construire

### 1. Onboarding (premier lancement uniquement)
- Bienvenue + explication en 3 étapes : « Tu passes un examen de départ → Profe te situe → On progresse ensemble par appels ».
- Choix : prénom, accent préféré (Latino neutre — par défaut / Mexique / Colombie / Argentine (voseo) / Chili / Pérou / varier les accents), voix du prof (liste avec bouton ▶ d'écoute), objectif (voyage, travail, études, culture, examen DELE), temps visé par jour (10 / 20 / 30 min).
- **Test micro** : vu-mètre en direct + « dis quelque chose » + vérification casque recommandé.
- Bouton final : « Passer mon examen de départ ».

### 2. Examen de départ (et examens de passage de niveau, même écran)
- Avant : écran d'explication (durée ~20 min, 5 épreuves, pas d'aide ni de correction pendant l'examen, conditions calmes).
- Pendant : même base que l'écran d'appel, MAIS :
  - frise des 5 épreuves en haut avec l'épreuve en cours : Charla, Comprensión, Gramática, Juego de rol, Opinión ;
  - minuteur par épreuve ;
  - **pas** de panneau de corrections, **pas** de bouton d'aide ;
  - sous-titres désactivables (par défaut : désactivés pour l'épreuve de compréhension).
- Après : écran « Profe corrige ta copie… » (animation), puis redirection vers le **Bulletin d'examen** (écran 6 en mode examen).

### 3. Tableau de bord (accueil)
- En haut : badge du niveau global (ex. « B1.1 »), barre de progression vers le sous-niveau suivant, série de jours 🔥, XP.
- **Gros bouton central « Appeler Profe 📞 »** + menu déroulant du mode (conversation libre, jeu de rôle, débat, révision ciblée).
- Graphique radar des 6 compétences (notes sur 20).
- Carte « Mission du jour » (ex. « Utilise 3 fois le subjonctif »).
- Carte « Révisions à faire » (nombre d'éléments dus).
- Carte « Dernier appel » (note, durée, lien vers le bilan).
- Carte « Prochain examen de passage » (conditions de déblocage et progression vers elles).

### 4. Écran d'appel ⭐ (le plus important)
- Centre : avatar du prof (cercle avec initiale ou illustration) qui change d'**état** : `listening` (onde qui suit ma voix), `thinking` (pulsation), `speaking` (onde qui suit sa voix), `waiting_patiently` (quand je cherche mes mots : petit indicateur doux, pas de pression).
- Sous l'avatar : **sous-titres en direct** des deux côtés (moi / Profe), le texte en cours d'écriture apparaît progressivement.
- Panneau latéral repliable **« Corrections »** : chaque erreur arrive en temps réel sous forme de carte : ma phrase avec l'erreur surlignée → la correction → explication courte en français → catégorie (ser/estar, subjonctif…).
- Barre du bas : minuteur, couper le micro, bouton « Aide en français » (envoie un événement `help_request`), afficher/masquer les sous-titres, **bouton rouge Raccrocher**.
- Indicateur de qualité : latence (ms) et état de connexion, discret.
- En raccrochant : écran de transition « Profe prépare ton bilan… » puis bilan d'appel.

### 5. Bilan d'appel
- Note globale sur 20 (grosse), niveau visé de l'appel, durée.
- Notes par compétence (6 barres) avec évolution vs moyenne (flèche ↑↓).
- **Appréciation du prof** (2–3 phrases en français, style bulletin).
- Top 3 des erreurs avec correction et explication, bouton « Ajouter aux révisions ».
- Vocabulaire nouveau (mot, traduction, exemple) avec ▶ prononciation.
- Transcription complète annotée (erreurs surlignées, survol = correction).
- Points gagnés (XP), mission réussie ou non.

### 6. Carnet de notes / Bulletin
- Onglet « Notes » : tableau de tous les appels (date, mode, durée, note globale, notes par compétence), filtres et tri.
- Onglet « Progression » : courbes des moyennes par compétence dans le temps, évolution du niveau CECR.
- Onglet « Bulletins » : un bulletin par période (semaine / mois) façon bulletin scolaire : moyenne par compétence, appréciation générale du prof, points forts, axes de travail.
- Onglet « Examens » : examen de départ + examens de passage, chacun ouvrable (même vue que le bulletin d'examen : niveau obtenu par compétence, note par épreuve, commentaire détaillé, plan de travail recommandé).

### 7. Parcours de compétences
- Colonnes ou chemin par niveau (A1 → C2). Chaque niveau contient des compétences (ex. B1 : « Raconter un souvenir », « Donner son opinion », « Exprimer une hypothèse simple »).
- États : verrouillée, en cours (barre de maîtrise %), validée ✅.
- Cliquer une compétence → détail + bouton « Travailler cette compétence en appel ».
- En fin de niveau : carte « Examen de passage » (verrouillé tant que les conditions ne sont pas remplies).

### 8. Révisions
- File des éléments dus (erreurs récurrentes + vocabulaire), type cartes.
- Chaque carte propose : « Révision express à l'oral » (mini-appel de 3 min centré dessus) ou révision rapide (voir la réponse, je savais / je ne savais pas).

### 9. Scénarios et personnages
- Galerie de jeux de rôle situés en Amérique latine (taquería à Mexico, taxi à Bogotá, location d'appartement à Buenos Aires, entretien d'embauche à Santiago, marché à Lima, médecin, négociation…) avec pays et ville, niveau minimum, durée, personnage (nom, accent, caractère, voix).
- Bouton « Appeler ce personnage ».

### 10. Paramètres
- Prof : voix, accent, vitesse de parole (slider), **patience** (temps de silence toléré avant qu'il reprenne la parole, slider 0.5–3 s), niveau de correction à l'oral (aucune / reformulations / explicites).
- Technique : modèle LLM (liste reçue de l'API), micro/sortie audio, affichage latence.
- Données : exporter mes données, réinitialiser mon niveau (repasser l'examen de départ).

## Navigation
Barre latérale (desktop) / barre du bas (mobile) : Accueil, Parcours, Révisions, Scénarios, Carnet de notes, Paramètres. L'écran d'appel et l'examen sont en plein écran, sans navigation.

## Contrat d'API (le backend respectera exactement ces formes)

Types partagés (`src/api/types.ts`) :

```ts
type CefrLevel = "A1" | "A2" | "B1" | "B2" | "C1" | "C2";
type SubLevel = `${CefrLevel}.${1 | 2}`;            // ex. "B1.1"
type SkillId = "listening" | "fluency" | "grammar" | "vocabulary" | "pronunciation" | "interaction";
// Libellés FR : Compréhension orale, Aisance à l'oral, Grammaire, Vocabulaire, Prononciation, Interaction

interface SkillScore { skill: SkillId; grade20: number; level: CefrLevel; trend: "up" | "down" | "flat"; }

interface Profile {
  name: string; globalLevel: SubLevel; progressToNext: number; // 0..1
  skills: SkillScore[]; streakDays: number; xp: number;
  placementDone: boolean; dueReviews: number;
  dailyMission: { text: string; done: boolean } | null;
  nextExam: { targetLevel: CefrLevel; unlocked: boolean; conditions: { label: string; met: boolean }[] };
}

interface ErrorItem {
  id: string; original: string; correction: string; explanationFr: string;
  category: string; severity: 1 | 2 | 3; turnIndex: number;
}

interface VocabItem { word: string; translationFr: string; example: string; audioUrl?: string; }

interface SessionReport {
  sessionId: string; date: string; mode: "free" | "roleplay" | "debate" | "review" | "exam";
  durationSec: number; targetLevel: SubLevel; grade20: number;
  skills: SkillScore[]; teacherCommentFr: string;
  topErrors: ErrorItem[]; allErrors: ErrorItem[]; newVocab: VocabItem[];
  transcript: { speaker: "user" | "teacher"; text: string; errorIds: string[] }[];
  xpGained: number; mission?: { text: string; done: boolean };
}

interface ExamReport extends SessionReport {
  examType: "placement" | "level_up"; resultLevel: SubLevel; passed?: boolean;
  sections: { id: "charla" | "comprension" | "gramatica" | "rol" | "opinion"; grade20: number; commentFr: string }[];
  strengthsFr: string[]; weaknessesFr: string[]; studyPlanFr: string[];
}
```

Endpoints REST :

| Méthode | Route | Réponse |
|---|---|---|
| GET | `/api/profile` | `Profile` |
| PUT | `/api/profile/onboarding` | body : prénom, accent, voix, objectif, temps/jour |
| GET | `/api/sessions?limit&offset` | `SessionReport[]` (version résumée acceptée) |
| GET | `/api/sessions/:id` | `SessionReport` |
| GET | `/api/exams` / `/api/exams/:id` | `ExamReport[]` / `ExamReport` |
| GET | `/api/report-cards?period=week\|month` | bulletins de période |
| GET | `/api/skills-tree` | niveaux → compétences (id, titre, état, maîtrise 0..1) |
| GET | `/api/reviews/due` | éléments à réviser |
| POST | `/api/reviews/:id/answer` | `{ knew: boolean }` |
| GET | `/api/scenarios` | liste des jeux de rôle et personnages |
| GET / PUT | `/api/settings` | paramètres |
| GET | `/api/voices` / `/api/models` | listes pour les paramètres |
| POST | `/api/call/start` | body `{ mode, scenarioId?, skillId?, reviewIds? }` → `{ sessionId }` |
| POST | `/api/exam/start` | body `{ examType }` → `{ sessionId }` |
| POST | `/api/offer` | négociation WebRTC Pipecat (géré par le SDK) |

Événements temps réel pendant un appel (reçus via les messages serveur RTVI de Pipecat, champ `type`) :

```ts
type LiveEvent =
  | { type: "state"; value: "listening" | "thinking" | "speaking" | "waiting_patiently" }
  | { type: "transcript"; speaker: "user" | "teacher"; text: string; final: boolean; turnIndex: number }
  | { type: "correction"; error: ErrorItem }
  | { type: "exam_section"; section: "charla" | "comprension" | "gramatica" | "rol" | "opinion"; remainingSec: number }
  | { type: "latency"; ms: number }
  | { type: "call_ended"; sessionId: string; reportReady: boolean };
```

Événements envoyés par l'interface : `{ type: "help_request" }`, `{ type: "toggle_subtitles", value: boolean }`, `{ type: "hang_up" }`.

## Types complémentaires (formes exactes déjà implémentées par le backend)

Le backend est déjà écrit pour ces routes. **Utilise exactement ces noms de champs** : le backend refuse tout champ inconnu (erreur 422). Mets-les dans `src/api/types.ts` avec les autres.

```typescript
type AccentId = "neutral" | "mexico" | "colombia" | "argentina" | "chile" | "peru" | "mixed";
// Libellés FR : Latino neutre, Mexique, Colombie, Argentine (voseo), Chili, Pérou, Varier les accents
type GoalId = "travel" | "work" | "studies" | "culture" | "dele";
type CorrectionMode = "none" | "recast" | "explicit";   // aucune / reformulations / explicites

// PUT /api/profile/onboarding (corps ; la réponse renvoie les mêmes champs, dailyMinutes en nombre)
interface OnboardingRequest { name: string; accent: AccentId; voice: string; goal: GoalId; dailyMinutes: 10 | 20 | 30; }

// GET /api/settings et réponse de PUT /api/settings
interface AppSettings {
  voice: string; accent: AccentId;
  speechRate: number;      // 0.5 à 1.5
  patienceSec: number;     // 0.5 à 3.0
  correctionMode: CorrectionMode;
  llmModel: string | null; // null = modèle par défaut
  inputDeviceId: string | null; outputDeviceId: string | null;
  showLatency: boolean;
}
// PUT /api/settings : corps partiel, seuls les champs envoyés sont modifiés
type AppSettingsUpdate = Partial<AppSettings>;

// GET /api/voices
interface Voice { id: string; name: string; accent: AccentId; gender: "female" | "male"; engine: string; sampleUrl?: string; }
// GET /api/models (peut être une liste vide si Ollama ne répond pas)
interface ModelInfo { name: string; sizeBytes?: number; parameterSize?: string; family?: string; }

// POST /api/call/start
interface CallStartRequest { mode: "free" | "roleplay" | "debate" | "review"; scenarioId?: string | null; skillId?: string | null; reviewIds?: string[] | null; }
// skillId = id d'une compétence du PARCOURS (SkillNode.id de /api/skills-tree), pas un SkillId comme "grammar".
// POST /api/exam/start
interface ExamStartRequest { examType: "placement" | "level_up"; }
// Réponse des deux
interface SessionStarted { sessionId: string; }

// GET /api/report-cards?period=week|month
interface ReportCard {
  id: string; period: "week" | "month";
  startDate: string; endDate: string;   // AAAA-MM-JJ
  label: string;                        // ex. « Semaine du 7 décembre »
  sessionsCount: number; totalMinutes: number;
  averageGrade20: number | null;
  skills: SkillScore[];
  appreciationFr: string; objectiveFr: string;
  strengthsFr: string[]; weaknessesFr: string[];
}

// GET /api/skills-tree → SkillsTreeLevel[]
interface SkillNode { id: string; title: string; descriptionFr: string; structures: string; state: "locked" | "in_progress" | "validated"; mastery: number; }
interface SkillsTreeLevel { level: CefrLevel; skills: SkillNode[]; }

// GET /api/reviews/due → ReviewItem[]
interface ReviewItem {
  id: string; kind: "error" | "vocab";
  front: string;    // phrase fautive, ou mot en espagnol
  back: string;     // correction, ou traduction
  hintFr?: string; category?: string; dueAt: string; sessionId?: string;
}
// POST /api/reviews/:id/answer
interface ReviewAnswerRequest { knew: boolean; }
interface ReviewAnswerResponse { id: string; knew: boolean; nextDueAt: string; }

// GET /api/scenarios → Scenario[]
interface Character { name: string; accent: string; personalityFr: string; descriptionEs: string; caracterEs: string; voice: string; }
interface Scenario {
  id: string; title: string; country: string; city: string;
  minLevel: CefrLevel; durationMin: number; descriptionFr: string;
  character: Character;
  situationEs: string; goalEs: string; complicationsEs: string;
}
```

Les champs marqués `?` sont **absents** du JSON quand ils n'ont pas de valeur (et non `null`).

## Livrables attendus
1. L'arborescence complète du projet.
2. Le code de chaque fichier (composants, pages, hooks, client API, mocks réalistes en espagnol d'Amérique latine, avec un apprenant francophone de niveau B1).
3. Un hook `useCall()` qui encapsule Pipecat et expose `state`, `transcripts`, `corrections`, `examSection`, `latency`, `hangUp()`, `askHelp()` ; en mode mock il rejoue un faux appel scénarisé de 2 minutes.
4. Un README : installation, lancement, comment passer des mocks au vrai backend.

Procède écran par écran. Commence par l'arborescence, les types, le client API et les mocks, puis l'écran d'appel (4), puis les autres.
