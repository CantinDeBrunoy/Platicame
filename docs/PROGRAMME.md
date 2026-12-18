# Platícame — Le programme d'apprentissage

> Sommaire validé par l'utilisateur le 18/12/2026 (T13). Les données complètes (tout le vocabulaire avec sa traduction, les jeux de rôle détaillés, les missions) sont dans `data/curriculum/` (un fichier JSON par sous-niveau, de A1.1 à B2.2), et le moteur qui choisit l'appel est dans `app/curriculum/`. Vérification : `python scripts/curriculum_check.py`.

## 1. Les principes

1. **Du concret vers l'abstrait, de soi vers le monde** : moi → mes proches → mon corps → ce que je mange et j'achète → ma ville → mes voyages → mon passé → mon travail → mes opinions → la société.
2. **Chaque unité réutilise les précédentes** : les prérequis sont explicites, et chaque mission oblige à ressortir le vocabulaire des unités d'avant.
3. **Vocabulaire et grammaire avancent ensemble** : on choisit la grammaire dont le thème a besoin (le marché va avec « ¿cuánto cuesta? », « me gusta » et les quantités ; le week-end passé va avec le pretérito ; l'enfance va avec l'imperfecto ; la recette va avec l'impératif).
4. **Une unité = 1 leçon, au moins 3 jeux de rôle, 1 mission.** Les jeux de rôle reprennent le même vocabulaire dans des situations, des pays et des personnages différents.
5. **La mission de fin d'unité** est un jeu de rôle plus long qui assemble l'unité et celles d'avant. On valide l'unité avec la mission.
6. **Un projet tous les 4 unités** : un « projet d'étape » à la fin de X.1, un « grand projet » à la fin de X.2. C'est une petite histoire en 3 scènes, plus une mission finale, qui assemble tout le sous-niveau. Le grand projet ouvre l'examen de passage.
7. **Les révisions sont espacées** (FSRS) à deux échelles : les mots et les erreurs reviennent dans chaque appel (`{{repasos}}`) ; les unités déjà validées reviennent sous forme d'un appel de révision, au plus 1 appel sur 4.
8. **Pas de hasard** : à état égal, le même appel est proposé. On ne rejoue jamais deux fois de suite le même jeu de rôle.
9. **Toute l'Amérique latine, sans cliché** : des gens ordinaires (pharmacienne, chauffeur, colocataire, cheffe d'équipe…) du Mexique, de Colombie, d'Argentine, du Pérou, du Chili, d'Équateur, de Bolivie, d'Uruguay, du Paraguay, du Costa Rica, du Guatemala, de Panamá, du Venezuela, de Porto Rico.
10. **Toujours de l'espagnol d'Amérique latine** : ustedes (jamais vosotros), carro, celular, computadora, departamento, papa, jugo, boleto, manejar, tomar (jamais coger). Les variantes régionales sont nommées (aguacate / palta, camión / colectivo / micro). Le voseo arrive avec les personnages du Río de la Plata à partir de A2.2 ; avant, les personnages argentins et uruguayens disent tú (ou usted).

## 2. Le parcours, de A1.1 à B2.2

> Les prénoms des personnages ci-dessous sont ceux du sommaire validé. Après la relecture du 18/12/2026, les données (`data/curriculum/`) font foi : un personnage a une seule identité partout (Daniela, rola de 26 ans, infirmière), et deux personnages différents joués par le tuteur ne partagent plus un prénom (renommages : Areli, Emilio, Mayra, Cristian, Arturo, Bruno, Gonzalo, Citlali, Lina, Fabiola, Fausto, Yuliana, Araceli…). Quelques prénoms de personnes seulement citées dans les textes, sans être jouées (Lucía, Tomás, Hernán, Marta, Rubén), reviennent encore d'une unité à l'autre. Les voix nationales (es-MX, es-CO…) ne servent qu'aux personnages de leur pays ; les autres ont es-LA-neutral-1, en attendant des voix de leur pays.

### Vue d'ensemble

| Sous-niveau | Unités | Projet |
|---|---|---|
| **A1.1** Les premiers pas | U01 Se présenter · U02 La famille · U03 Le corps et la santé · U04 Les fruits et le marché | Étape : premier week-end dans une famille à Quito |
| **A1.2** La vie de tous les jours | U05 Les repas et le restaurant · U06 La boulangerie et les commerces · U07 Ma journée · U08 Se déplacer en ville | Grand projet A1 : une journée en solo à Oaxaca |
| **A2.1** Bouger et s'installer | U09 Les transports · U10 Le logement · U11 La météo et les vêtements · U12 Le week-end dernier | Étape : déménager à Medellín |
| **A2.2** Raconter et prévoir | U13 Les voyages · U14 L'enfance · U15 Les projets et les invitations · U16 Chez le médecin | Grand projet A2 : un week-end chez des amis à Guadalajara |
| **B1.1** Le travail et les histoires | U17 Le travail et les études · U18 Raconter une anecdote · U19 Donner son avis et des conseils · U20 Réclamer et résoudre un problème | Étape : un nouveau poste à Lima |
| **B1.2** Le monde autour de moi | U21 Cuisiner · U22 La ville et la nature · U23 La culture et les loisirs · U24 Si je pouvais… | Grand projet B1 : un mois de volontariat au Costa Rica |
| **B2.1** Argumenter et négocier | U25 Débattre · U26 Négocier · U27 Rapporter des paroles · U28 L'actualité et les médias | Étape : la coopérative de café |
| **B2.2** Nuancer et faire face | U29 Regrets et hypothèses sur le passé · U30 Le monde professionnel · U31 Identité et société · U32 L'imprévu et les démarches | Grand projet B2 : un festival de cinéma latino-américain |
| **C1** (ébauche) | 8 unités, voir la fin de la section 2 | Grand projet C1 |

Chaque unité donne, ci-dessous : l'objectif « je sais… », des exemples de mots-clés (la liste complète, de 20 à 40 mots avec leur traduction, est dans `data/curriculum/`), la grammaire, les prérequis, les jeux de rôle (lieu — personnage — but) et la mission. Les jeux de rôle marqués ★ reprennent un scénario qui existe déjà dans `GET /api/scenarios`.

---

### A1.1 — Les premiers pas

#### U01 · Se présenter
- **Je sais** saluer, dire comment je m'appelle, d'où je viens, où j'habite et ce que je fais, et poser les mêmes questions.
- **Mots-clés** : hola, buenos días, buenas tardes, ¿qué tal?, mucho gusto, encantado / encantada, hasta luego, chao ; francés / francesa, mexicano / mexicana, colombiano… ; ingeniero, profesora, estudiante, médico, mesero ; el celular, el correo ; l'alphabet ; les nombres de 0 à 20.
- **Grammaire** : ser (soy, eres, es), llamarse, présent de vivir et trabajar, tú et usted, masculin et féminin des nationalités, les questions (¿cómo?, ¿de dónde?, ¿dónde?, ¿qué?).
- **Prérequis** : aucun.
- **Jeux de rôle** :
  1. Aéroport El Dorado, Bogotá — Camila, agente de migration aimable mais méthodique — répondre aux questions d'arrivée : nom, nationalité, profession, adresse du séjour.
  2. Cours de salsa, Cali — Jhon Fredy, professeur de danse — se présenter au groupe et retenir le prénom et le métier de deux autres élèves.
  3. Accueil d'un espace de coworking, Ciudad de México — Mariana, réceptionniste — s'inscrire : épeler son nom, donner son numéro de celular et son correo.
- **Mission** : premier jour dans une école de langues à Oaxaca. Itzel, la responsable, te présente à un autre élève, Kenji. Tu te présentes en entier (nom, pays, métier, où tu loges), tu épelles ton nom pour la liste, et tu poses trois questions à Kenji.

#### U02 · La famille et les amis
- **Je sais** présenter ma famille et mes amis, dire leur âge et les décrire simplement.
- **Mots-clés** : el papá, la mamá, los papás, el hermano, la hermana, el hijo, la hija, el esposo, la esposa, el novio, la novia, los abuelos, el tío, la prima, el amigo, el perro, el gato ; alto, bajo, joven, mayor, simpático, divertido, tranquilo, cariñoso ; les nombres de 20 à 100.
- **Grammaire** : tener (tengo dos hermanos, tiene treinta años), les possessifs (mi, tu, su, mis, nuestro), l'accord des adjectifs, ser pour décrire, hay, les articles.
- **Prérequis** : U01.
- **Jeux de rôle** :
  1. Déjeuner du dimanche, Medellín — Doña Gloria, la grand-mère de ton ami, très curieuse — répondre à toutes ses questions sur ta famille.
  2. Appel vidéo, Santiago — Sebastián, ton futur colocataire — faire connaissance avant ton arrivée : la famille, les amis, les animaux.
  3. Fête d'anniversaire, Mérida — Valeria, la cousine de l'hôte — elle te présente les invités : retrouver qui est le frère, la tante, le novio…
- **Mission** : soirée chez la famille Quispe, à Arequipa. On regarde un album photo. Tu te présentes aux nouveaux arrivés (U01), tu montres ta famille sur ton celular, et tu décris trois personnes de l'album.

#### U03 · Le corps et la santé
- **Je sais** nommer les parties du corps, dire comment je me sens et où j'ai mal, et comprendre un conseil simple.
- **Mots-clés** : la cabeza, los ojos, la nariz, la boca, los dientes, la oreja, la garganta, la espalda, el brazo, la mano, el dedo, el estómago, la panza, la pierna, la rodilla, el pie ; cansado, enfermo, la gripa / la gripe, la fiebre, la tos ; la farmacia, la pastilla, el jarabe, la curita.
- **Grammaire** : estar pour l'état (estoy cansado), me duele / me duelen (premier contact avec la construction de gustar), tener hambre / sed / frío / calor / sueño / fiebre, muy et un poco, ¿qué te pasa?
- **Prérequis** : U02.
- **Jeux de rôle** :
  1. Pharmacie, Asunción — Doña Ramona, pharmacienne patiente — expliquer qu'on a mal à la tête et à la gorge, et acheter le bon médicament.
  2. Salle de sport, Monterrey — Lalo, coach enthousiaste — après la séance, dire où on a mal et ce qu'on peut faire ou pas.
  3. Maison d'hôtes, La Paz — Doña Elena, la propriétaire, un peu inquiète — premier jour à 3 600 m : dire ce que tu ressens et comprendre ses conseils.
- **Mission** : à la clinique de Cusco. À l'accueil, tu donnes ton nom, ton âge et ta nationalité (U01), tu dis avec qui tu voyages (U02), puis tu décris tes symptômes au docteur Mamani et tu répètes ses conseils pour vérifier que tu as bien compris.

#### U04 · Les fruits et le marché
- **Je sais** acheter des fruits et des légumes : demander le prix, choisir la quantité, dire ce que j'aime.
- **Mots-clés** : el mango, la papaya, la piña, el plátano / el banano, la naranja, el limón, la fresa / la frutilla, el durazno, la sandía, el aguacate / la palta, la guayaba, el maracuyá, el tomate, la cebolla, la papa, el elote / el choclo, el chile / el ají ; les couleurs ; un kilo, medio kilo, una docena, una bolsa ; maduro, dulce, rico, barato, caro ; les nombres jusqu'à 1 000.
- **Grammaire** : ¿cuánto cuesta? / ¿cuánto cuestan?, quiero / quisiera, les démonstratifs (este, esta, estos), me gusta / me gustan, les quantités (un kilo de), l'accord des couleurs.
- **Prérequis** : U02.
- **Jeux de rôle** :
  1. ★ Marché de Surquillo, Lima — Doña Rosa, vendeuse chaleureuse — acheter de quoi faire un ceviche (limones, cebolla roja, ají) ; le poisson, elle t'envoie au puesto d'à côté (scénario `mercado-lima`).
  2. Marché de Paloquemao, Bogotá — Don Efraín, vendeur de fruits — goûter des fruits inconnus (lulo, granadilla, uchuva), dire si on aime, en acheter.
  3. Feria de quartier, Santiago — Marisol, vendeuse qui parle vite — acheter frutillas et paltas pour un pique-nique avec cinq mille pesos.
- **Mission** : au marché de Coyoacán, à Ciudad de México, avec Lupita, ta voisine. Tu te présentes (U01), tu expliques que ta sœur arrive demain et qu'elle est malade (U02, U03), et tu achètes les fruits pour lui faire un jugo, avec deux cents pesos.

#### Projet d'étape A1.1 · Premier week-end dans une famille à Quito
- **Assemble** : U01 à U04.
- **Scènes** :
  1. L'arrivée — la famille Andrade : se présenter, présenter sa famille, apprendre les prénoms de tous.
  2. Le lendemain matin — Doña Carmen, la mère : expliquer que tu as mal à la tête à cause de l'altitude et comprendre ses conseils.
  3. Au marché Santa Clara — Mateo, le fils de douze ans : acheter les fruits du petit-déjeuner.
- **Mission finale** : le déjeuner du dimanche. Les oncles arrivent : tu te présentes, tu parles de ta famille, tu dis comment tu te sens, et tu proposes le jugo que tu as préparé (qui aime quoi ?).

### A1.2 — La vie de tous les jours

#### U05 · Les repas et le restaurant
- **Je sais** commander un repas, dire ce que j'aime ou pas, poser une question sur un plat et demander la cuenta.
- **Mots-clés** : el desayuno, el almuerzo, la comida, la cena, la sopa, el arroz, los frijoles / los porotos, el pollo, la carne, el pescado, los huevos, la ensalada, las papas fritas, el postre, el jugo, el agua con gas / sin gas, el vaso, la cuchara, el tenedor, el cuchillo, la servilleta, el menú del día, la cuenta, la propina, el mesero / la mesera, picante, salado.
- **Grammaire** : gustar et encantar en entier (me gusta el café, me gustan los frijoles, ¿te gusta…?, a mí también / a mí tampoco), quisiera / ¿me trae…?, para mí…, ¿qué me recomienda?, usted au restaurant.
- **Prérequis** : U04.
- **Jeux de rôle** :
  1. ★ Taquería, Ciudad de México — Don Chuy, taquero blagueur — commander des tacos, choisir les salsas, payer sans monnaie (scénario `taqueria-cdmx`).
  2. Parrilla, Córdoba (Argentine) — Rodrigo, serveur, vouvoie les clients — commander pour deux, dont une personne végétarienne.
  3. Café, Cartagena — Yuleidis, serveuse — commander un petit-déjeuner (arepa de huevo, jugo de corozo) et signaler une erreur dans la commande.
- **Mission** : à San José, au Costa Rica, au restaurant de Doña Marta. Tu commandes pour ta famille en visite (U02) ; ton père a mal au ventre et ne mange pas épicé (U03) ; tu choisis un dessert aux fruits (U04) ; tu demandes la cuenta et tu laisses la propina.

#### U06 · La boulangerie et les commerces
- **Je sais** faire des courses dans les petits commerces : demander s'ils ont un produit, les horaires, et payer.
- **Mots-clés** : la panadería, el pan, el bolillo, la concha, las medialunas, el pan de bono, la marraqueta, el pastel / la torta, la tienda, el supermercado, la papelería, la ferretería, abierto, cerrado, abre, cierra, el horario, el cambio, el vuelto, en efectivo, con tarjeta, la bolsa, el recibo ; les jours de la semaine.
- **Grammaire** : ¿tiene…? / ¿hay…?, l'heure (es la una, son las ocho, a las nueve y media), ¿a qué hora abre?, les nombres jusqu'à 10 000, les pronoms lo / la / los / las (me lo llevo).
- **Prérequis** : U05.
- **Jeux de rôle** :
  1. Panadería, Ciudad de México — Don Toño, boulanger — acheter le pan dulce pour le petit-déjeuner du bureau et demander ce qui sort du four.
  2. Tienda de barrio, Bogotá — Don Jairo, épicier — acheter de quoi faire un pique-nique : il n'a pas tout et propose autre chose.
  3. Panadería, Valparaíso — Don Lucho, boulanger — il est 19 h 50, la boutique ferme à 20 h et il te faut du pain pour six personnes.
- **Mission** : à Antigua, au Guatemala, tu prépares le petit-déjeuner de tes amis. Tu achètes le pain chez Doña Herlinda, les fruits chez Don Mario (U04), tu demandes les horaires du dimanche, puis tu expliques à tes amis ce que tu as acheté et tu leur demandes ce qu'ils aiment (U05).

#### U07 · Ma journée
- **Je sais** raconter ma journée habituelle, dire à quelle heure et à quelle fréquence je fais les choses.
- **Mots-clés** : despertarse, levantarse, bañarse, vestirse, desayunar, almorzar, salir, volver, cocinar, acostarse ; temprano, tarde, siempre, a veces, nunca, todos los días, de lunes a viernes, los fines de semana ; la mañana, la tarde, la noche ; la oficina, el trabajo.
- **Grammaire** : les verbes pronominaux (me levanto), les irréguliers à diphtongue (empiezo, vuelvo, duermo), l'heure, la fréquence, primero / después / luego / al final.
- **Prérequis** : U06.
- **Jeux de rôle** :
  1. Échange linguistique, Guadalajara — Diego, étudiant — comparer vos journées et trouver un moment pour vous voir.
  2. Colocation, Bogotá — Daniela, nouvelle colocataire — s'organiser le matin : qui se douche à quelle heure, qui fait le café.
  3. Radio locale, Arequipa — Paola, animatrice de l'émission « Un día en la vida de… » — raconter ta journée type en direct.
- **Mission** : à Santiago, ta sœur arrive pour une semaine (U02). Avec Felipe, ton colocataire, vous organisez la semaine : les horaires de chacun, qui fait les courses (U06), ce qu'on mange chaque soir (U05).

#### U08 · Se déplacer en ville
- **Je sais** demander et comprendre un chemin, situer un lieu et dire où je vais.
- **Mots-clés** : la calle, la avenida, la cuadra, la esquina, el semáforo, la plaza, el parque, la iglesia, el banco, el hospital, el museo, la parada, el centro, el barrio ; a la derecha, a la izquierda, derecho, cerca, lejos, al lado de, enfrente de, entre, detrás de ; doblar, seguir, cruzar, caminar, llegar.
- **Grammaire** : estar pour situer (¿dónde está…?), hay ou está, les prépositions de lieu, l'impératif tú affirmatif (dobla, sigue, cruza), ir a + lieu, al et del.
- **Prérequis** : U06.
- **Jeux de rôle** :
  1. Centre historique, Ciudad de México — Fernanda, policière touristique — trouver à pied le Palacio de Bellas Artes.
  2. Quartier de Chapinero, Bogotá — Don Wilson, portier de ton immeuble — comprendre le chemin de la pharmacie et de la boulangerie.
  3. Cerro Alegre, Valparaíso — Javiera, étudiante — tu te perds dans les escaliers en cherchant ton hostal ; elle parle vite.
- **Mission** : à Miraflores, à Lima, ton amie Lucía te guide par téléphone jusqu'à chez elle. Tu suis ses indications, tu t'arrêtes acheter le pain et les fruits en route (U04, U06), tu dis à quelle heure tu arrives (U07) et tu décris où tu es quand tu te perds.

#### Grand projet A1 · Une journée en solo à Oaxaca
- **Assemble** : U01 à U08.
- **Scènes** :
  1. Le petit-déjeuner à la maison d'hôtes — Doña Guadalupe et deux autres voyageurs : se présenter, raconter sa journée habituelle chez soi (U01, U02, U07).
  2. Le marché Benito Juárez — deux vendeurs : acheter fruits et pain pour le déjeuner (U04, U06).
  3. Jusqu'à Santo Domingo, puis la fonda — un passant, puis Don Fermín, le cuisinier : trouver son chemin et commander (U08, U05).
- **Mission finale** : le soir, tu as perdu ton groupe. Tu appelles Doña Guadalupe : tu dis où tu es, que tu as mal aux pieds et faim (U03), ce que tu as dans ton sac, et tu comprends le chemin du retour et l'heure du dîner.
- **Ouvre** : l'examen de passage vers A2 (avec la règle des notes, voir section 4).

### A2.1 — Bouger et s'installer

#### U09 · Les transports
- **Je sais** choisir un transport, acheter un billet, demander un horaire et gérer un retard.
- **Mots-clés** : el bus, el camión (Mexique), el colectivo (Argentine), la micro (Chili), el metro, el taxi, el avión, el vuelo, el boleto / el pasaje, ida y vuelta, el asiento, la terminal, la salida, la llegada, el horario, la demora, atrasado, la maleta, la mochila, el carro / el auto, manejar, estacionar, la gasolinera.
- **Grammaire** : les comparatifs (más rápido que, tan caro como, el más barato), ir en / a pie, tardar, se puede…, ir a + infinitif (voy a tomar el bus).
- **Prérequis** : U08.
- **Jeux de rôle** :
  1. Terminal TAPO, Ciudad de México — Rocío, guichetière — acheter un billet pour Oaxaca, choisir l'horaire et le siège.
  2. ★ Taxi depuis l'aéroport, Bogotá — Don Álvaro, chauffeur poli et bavard — donner l'adresse, gérer le trancón et demander un reçu (scénario `taxi-bogota`).
  3. Aéroport Jorge Chávez, Lima — Carlos, agent de la compagnie — ton vol pour Cusco est retardé : obtenir une autre solution.
- **Mission** : rejoindre tes amis à Puebla. Avec ta colocataire Daniela, tu compares le bus et le covoiturage (U09), tu achètes le billet, tu préviens ton ami Óscar de ton heure d'arrivée (U07), et à l'arrivée il te guide jusqu'à chez lui (U08).

#### U10 · Le logement
- **Je sais** décrire un logement, réserver un hôtel ou une chambre, et signaler un problème.
- **Mots-clés** : la casa, el departamento, el cuarto, la recámara, la sala, la cocina, el baño, el comedor, el balcón, el piso (l'étage), el elevador, la cama, el sofá, el clóset, la regadera / la ducha, la llave, el wifi, la luz, el agua caliente, rentar / alquilar / arrendar, la renta, el depósito, el hostal, la reservación.
- **Grammaire** : hay / está / tiene, ser ou estar (la casa es grande, la cocina está sucia), les ordinaux (primer piso, segundo), muy / bastante / demasiado.
- **Prérequis** : U08.
- **Jeux de rôle** :
  1. Hôtel, Oaxaca — Lupita, réceptionniste fatiguée en fin de service — ta réservation n'apparaît pas : obtenir une chambre ce soir au même prix.
  2. Location meublée, Medellín — Natalia, la propriétaire — il n'y a pas d'eau chaude et le wifi ne marche pas.
  3. Visite d'un departamento, Santiago (Ñuñoa) — Ignacio, agent immobilier — poser les bonnes questions : prix, pièces, étage, quartier.
- **Mission** : arriver dans ton departamento à Mérida. Tu arrives en taxi (U09), tu ne trouves pas l'immeuble (U08), Doña Pily te fait visiter, tu signales deux problèmes, et tu demandes où acheter à manger dans le quartier (U06).

#### U11 · La météo et les vêtements
- **Je sais** parler du temps qu'il fait et des saisons, et acheter des vêtements adaptés.
- **Mots-clés** : hace calor / frío / sol / viento, llueve, está nublado, la temporada de lluvias, la temporada seca, el invierno, el verano ; la camisa, la playera / la remera / la polera, el pantalón, los jeans, la falda / la pollera, el vestido, el suéter / el buzo / la chompa, la chamarra / la campera / la chaqueta, los zapatos, los tenis, la gorra, el paraguas, los lentes de sol, la talla, el probador, la oferta.
- **Grammaire** : hacer, estar et haber pour la météo, comparatifs et superlatifs, este / ese / aquel, quedar (me queda grande : construction de gustar), ¿me lo puedo probar?, tener que + infinitif.
- **Prérequis** : U06.
- **Jeux de rôle** :
  1. Magasin de vêtements, Bogotá — Andrea, vendeuse — il fait froid et il pleut : acheter une chaqueta et un paraguas ; la taille ne va pas.
  2. Centre commercial, Guayaquil — Kevin, vendeur de chaussures — il fait chaud et humide : trouver des tenis légers et les échanger contre une autre pointure.
  3. Appel avec Valentina, amie à Santiago — elle t'invite en juillet, en plein hiver : comprendre le climat et faire la liste de la valise.
- **Mission** : préparer un tour du Pérou avec Gabriel, agent de voyages à Lima : Lima grise, Cusco froid et en altitude (U03), puis l'Amazonie chaude. Vous choisissez les transports (U09), les hôtels (U10) et ce qu'il faut emporter.

#### U12 · Le week-end dernier
- **Je sais** raconter ce que j'ai fait hier ou le week-end dernier, en enchaînant les actions.
- **Mots-clés** : ayer, anteayer, anoche, el sábado pasado, la semana pasada, hace dos días, primero, después, luego, más tarde, al final ; ir al cine, ver una serie, salir con amigos, hacer una carne asada / un asado, ir a la playa, visitar a, descansar, limpiar, jugar fútbol, bailar, una fiesta, un concierto, un partido.
- **Grammaire** : le pretérito indefinido, réguliers et irréguliers fréquents (fui, hice, tuve, estuve, vi, di), y compris pour aujourd'hui (hoy desayuné temprano), les marqueurs de temps, les connecteurs du récit.
- **Prérequis** : U07.
- **Jeux de rôle** :
  1. Lundi matin au bureau, Monterrey — Paty, collègue bavarde — raconter vos week-ends l'un après l'autre.
  2. Objets trouvés du métro, Santiago — Don Patricio, employé — tu as perdu ton sac samedi : retracer ta journée pour le retrouver.
  3. Message vocal, Cali — Ana Lucía, ta professeure de salsa — tu as manqué le cours samedi : expliquer pourquoi et ce que tu as fait.
- **Mission** : le lundi, tu racontes à Felipe, ton colocataire, ton week-end à Puebla : le voyage (U09), le logement (U10), la météo et ce que tu avais oublié dans la valise (U11), ce que vous avez mangé (U05).

#### Projet d'étape A2.1 · Déménager à Medellín
- **Assemble** : U09 à U12.
- **Scènes** :
  1. La terminal de Bogotá — Yesid, guichetier : acheter le billet de bus pour Medellín et gérer un retard (U09).
  2. Deux visites — Natalia puis Don Hernando, propriétaires : visiter, comparer, choisir un departamento (U10).
  3. Le centre commercial — Laura, vendeuse : acheter des vêtements pour un climat de « printemps éternel » (U11).
- **Mission finale** : appel de Doña Gloria (la grand-mère de U02), qui veut tout savoir : tu lui racontes au passé ton déménagement, le voyage, l'appartement choisi et tes achats (U12).

### A2.2 — Raconter et prévoir

#### U13 · Les voyages
- **Je sais** raconter un voyage, réserver une excursion et donner mes impressions.
- **Mots-clés** : el viaje, las vacaciones, el pasaporte, el equipaje, la excursión, el tour, el guía, la playa, la montaña, el volcán, el lago, la selva, el desierto, las ruinas, el pueblo, el paisaje, la vista, el recuerdo, conocer, recorrer, subir, acampar, impresionante, precioso, inolvidable.
- **Grammaire** : les irréguliers du pretérito (estuve, pude, quise, vine, dije, traje), conocer ou saber, ¡qué + adjectif!, me encantó / me gustó (gustar au passé), hace + durée.
- **Prérequis** : U09, U12.
- **Jeux de rôle** :
  1. ★ Hostal de San Blas, Cusco — Wilmer, réceptionniste qui parle lentement — réserver l'excursion à la Vallée sacrée (scénario `hostal-cusco`).
  2. Agence d'excursions, San Pedro de Atacama — Cristian, guide — raconter ce que tu as déjà vu pour qu'il te conseille la suite.
  3. Retour à l'aéroport de Tocumen, Ciudad de Panamá — Yariela, agente de contrôle — dire où tu as voyagé et ce que tu rapportes.
- **Mission** : l'interview pour le blog de voyage de Ximena, à Guadalajara. Tu racontes ton tour du Pérou : les transports, le logement, la nourriture, ton mal de l'altitude (U03, U05, U09, U10), et tu recommandes un endroit.

#### U14 · L'enfance
- **Je sais** décrire comment c'était avant, mes habitudes d'enfant, et comparer avec aujourd'hui.
- **Mots-clés** : de niño / de niña, cuando era chico, la escuela, el colegio, la maestra, el recreo, el barrio, los vecinos, jugar a la pelota, andar en bicicleta, las vacaciones de verano, los juguetes, la casa de los abuelos, antes, ahora, todos los veranos, siempre.
- **Grammaire** : le pretérito imperfecto (era, tenía, había, iba, jugaba), soler + infinitif, antes / ahora, un premier contraste entre le décor (imperfecto) et l'événement (indefinido), sans le systématiser.
- **Prérequis** : U12.
- **Jeux de rôle** :
  1. Banc d'un parc, Montevideo — Don Aurelio, 82 ans, ancien cheminot (voseo) — il raconte son quartier d'avant et te demande comment c'était chez toi.
  2. École primaire, Cuenca — Mayra, institutrice — elle prépare un exposé « les écoles du monde » : comment était ton école ?
  3. Museo del Juguete Antiguo, Ciudad de México — Memo, guide — reconnaître les jouets et dire à quoi tu jouais.
- **Mission** : vingt ans plus tard chez les Quispe, à Arequipa (U02). Abuela Teodora sort des photos d'il y a quarante ans : tu décris comment c'était, tu racontes un souvenir de ton enfance, tu compares avec ta famille aujourd'hui.

#### U15 · Les projets et les invitations
- **Je sais** parler de mes projets, inviter, accepter ou refuser poliment et fixer un rendez-vous.
- **Mots-clés** : el plan, la invitación, el cumpleaños, la reunión, la fiesta, el asado, la carne asada, el paseo, juntarse, ¿te late? (Mexique), ¿te tinca? (Chili), ¿te provoca? (Colombie), ¿qué tal si…?, dale, con gusto, me encantaría, no puedo, tengo un compromiso, otro día, pasado mañana, el próximo fin de semana ; les dates.
- **Grammaire** : ir a + infinitif, pensar + infinitif, querer / poder / tener que + infinitif, ¿por qué no…?, ¿qué tal si…?, les dates (el quince de marzo).
- **Prérequis** : U07, U12.
- **Jeux de rôle** :
  1. Asado, Rosario — Facundo, ami (voseo) — il t'invite dimanche : accepter, demander quoi apporter et l'adresse.
  2. Collègue, Lima — Melissa — elle propose une sortie : refuser poliment et proposer une autre date.
  3. Anniversaire surprise, Ciudad de Guatemala — Josué, frère de Paola — organiser qui apporte quoi, quand et où.
- **Mission** : ton ami français arrive à Ciudad de México. Avec Andrés, ton ami chilango, vous préparez sa semaine : le programme de chaque jour (U07), les transports (U09), les restaurants (U05), les vêtements selon la météo (U11), et tu invites Andrés à un dîner.

#### U16 · Chez le médecin
- **Je sais** expliquer des symptômes et depuis quand, comprendre un diagnostic et les consignes d'un traitement.
- **Mots-clés** : el consultorio, la cita, el doctor / la doctora, el síntoma, la alergia, la infección, la herida, la quemadura de sol, la receta, el medicamento, el antibiótico, la inyección, cada ocho horas, en ayunas, la presión, el seguro médico, mareado, vomitar, toser, estornudar.
- **Grammaire** : desde / desde hace (me duele desde ayer), le pretérito pour l'histoire des symptômes (ayer comí…), l'impératif usted et tú, affirmatif et négatif (tome, no tome), tener que / hay que.
- **Prérequis** : U03, U12.
- **Jeux de rôle** :
  1. ★ Cabinet médical, Guadalajara — Dra. Hernández, calme et précise — mal au ventre depuis hier : décrire et comprendre le traitement (scénario `medico-guadalajara`).
  2. Urgences, Cartagena — Dr. Ospina — coup de soleil et déshydratation après une journée à la plage.
  3. Pharmacie, Buenos Aires — Mercedes, pharmacienne (voseo) — comprendre la posologie et les précautions.
- **Mission** : à Cusco, ton ami Tomás est malade. Tu appelles la clinique et décris ses symptômes, tu racontes ce que vous avez mangé (U05, U12), tu comprends le traitement, tu achètes les médicaments (U06), puis tu changes vos billets et le programme (U09, U15).

#### Grand projet A2 · Un week-end chez des amis à Guadalajara
- **Assemble** : U01 à U16, surtout se déplacer, acheter, manger et se présenter.
- **Scènes** :
  1. Le départ — Rocío à la terminal de Ciudad de México, puis un message à Ximena : acheter le billet, prévenir de l'heure d'arrivée (U09, U15).
  2. L'arrivée à Chapalita — un voisin, puis la famille Gutiérrez : trouver la maison, se présenter aux parents de Ximena (U01, U02, U08, U10).
  3. Le samedi — Don Chema au marché San Juan de Dios : acheter les ingrédients du déjeuner du dimanche, puis manger une torta ahogada (U04, U05, U06).
- **Mission finale** : le déjeuner du dimanche avec toute la famille. Tu racontes ton voyage et ton samedi (U12, U13), tu parles de ton enfance avec la grand-mère (U14), tu parles de tes projets (U15), et tu remercies.
- **Ouvre** : l'examen de passage vers B1.

### B1.1 — Le travail et les histoires

#### U17 · Le travail et les études
- **Je sais** parler de mon métier et de mon parcours, décrire mes tâches et mes conditions de travail.
- **Mots-clés** : el puesto, la empresa, el jefe / la jefa, el compañero de trabajo, el sueldo, el horario, el turno, la reunión, el proyecto, la entrevista, el currículum / la hoja de vida, la experiencia, la carrera, la maestría, contratar, renunciar, ascender ; la chamba (Mexique), la pega (Chili), el laburo (Argentine).
- **Grammaire** : llevar + gérondif (llevo cinco años trabajando), desde hace, estar + gérondif, acabar de + infinitif, le se impersonnel (se trabaja mucho).
- **Prérequis** : U07, U14.
- **Jeux de rôle** :
  1. ★ Entretien d'embauche, Santiago — Francisca Rojas, recruteuse exigeante — présenter ton expérience et négocier (scénario `entrevista-santiago`).
  2. Premier jour dans une jeune entreprise, Bogotá — Juliana, la cheffe — elle présente l'équipe et tes tâches : poser des questions.
  3. Soirée entre collègues, Ciudad de México — Arturo, ingénieur — échanger sur vos métiers et vos parcours.
- **Mission** : à Monterrey, ta cheffe Leticia Garza te propose une mission de trois mois à Lima. Tu parles de ton expérience, puis tu négocies le logement (U10), les transports (U09) et les dates (U15).

#### U18 · Raconter une anecdote
- **Je sais** raconter une anecdote vivante : le décor, ce qui s'est passé, comment ça s'est fini.
- **Mots-clés** : de repente, en ese momento, mientras, de pronto, al rato, entonces, por suerte, por desgracia, resulta que, al final, me di cuenta de que, me asusté, me equivoqué, perderse, olvidarse, el susto, la vergüenza, la casualidad.
- **Grammaire** : le contraste indefinido / imperfecto, systématisé ; estar + gérondif au passé (estaba caminando cuando…) ; le plus-que-parfait (había salido) ; les connecteurs du récit.
- **Prérequis** : U13, U14.
- **Jeux de rôle** :
  1. Soirée chez des amis, Buenos Aires — Agustina (voseo) — elle raconte une anecdote d'avion et attend la tienne.
  2. Assurance voyage, Ciudad de Panamá — Gabriela, agente — raconter précisément le vol de ton celular pour la déclaration.
  3. Émission de radio, Barranquilla — « El Mono », animateur — raconter ton anecdote la plus gênante pour le concours.
- **Mission** : la sobremesa chez Daniela, à Bogotá (U07). Tu racontes en détail ton voyage le plus raté : transports, logement, maladie (U09, U10, U16), et tu réponds aux questions de tout le monde.

#### U19 · Donner son avis et des conseils
- **Je sais** donner et justifier mon avis, dire si je suis d'accord, et conseiller quelqu'un.
- **Mots-clés** : creo que, me parece que, en mi opinión, estoy de acuerdo, tienes razón, depende, por un lado, por otro lado, sin embargo, aunque, por eso, te recomiendo, te aconsejo, deberías, lo mejor es, vale la pena, ojalá.
- **Grammaire** : le subjonctif présent (formation et irréguliers : sea, vaya, tenga, haga), no creo que + subjonctif, te recomiendo que + subjonctif, es importante que + subjonctif, ojalá + subjonctif, deberías + infinitif.
- **Prérequis** : U17.
- **Jeux de rôle** :
  1. Podcast de conseils, Ciudad de México — Ana Paula, animatrice — elle lit le problème d'un auditeur et tu le conseilles.
  2. Ami, Lima — Renzo — il hésite entre deux offres d'emploi : l'aider à choisir.
  3. Réunion de copropriété, Santiago — Don Hernán — il veut interdire les vélos dans le hall : donner ton avis.
- **Mission** : le conseil de la colocation à Bogotá, avec Daniela et Sergio. Vous fixez de nouvelles règles (ménage, invités, courses : U06, U07, U10) : tu donnes ton avis, tu conseilles, tu acceptes un compromis.

#### U20 · Réclamer et résoudre un problème
- **Je sais** réclamer poliment, expliquer un problème de produit ou de service et obtenir une solution.
- **Mots-clés** : la garantía, el reembolso, el cambio, la devolución, la factura, el servicio al cliente, el reclamo, la queja, roto, no funciona, el cargador, la pantalla, el plan de celular, la señal, el técnico, cobrar de más, el cargo, a meses sin intereses.
- **Grammaire** : les doubles pronoms (se lo, me lo), quería + infinitif et ¿podría…? (politesse), estar + participe (está roto), le passif simple, para que + subjonctif.
- **Prérequis** : U06, U19.
- **Jeux de rôle** :
  1. Magasin d'électronique, Ciudad de México — Brenda, vendeuse — ton celular neuf ne charge pas : obtenir un échange.
  2. Service client d'internet, Bogotá — Jonathan, téléconseiller — on t'a facturé deux fois.
  3. Laverie, Montevideo — Doña Nelly (voseo) — ta chemise est revenue abîmée.
- **Mission** : à Lima, tout tombe en panne la même semaine. Tu appelles Maricarmen, l'administratrice de ton immeuble : l'eau chaude (U10), un colis perdu, le wifi, et tu proposes des solutions (U19).

#### Projet d'étape B1.1 · Un nouveau poste à Lima
- **Assemble** : U17 à U20.
- **Scènes** :
  1. L'entretien — Carlos Aliaga, directeur des opérations (U17).
  2. L'installation — Kiara, du service client : la ligne de celular et internet ne marchent pas (U20, U10).
  3. Le premier afterwork — tes collègues : raconter une anecdote (U18), donner ton avis sur la ville (U19).
- **Mission finale** : le bilan du premier mois avec ta cheffe : ce qui s'est passé (U18), ce qui va et ne va pas, tes propositions (U19, U20).

### B1.2 — Le monde autour de moi

#### U21 · Cuisiner
- **Je sais** expliquer une recette pas à pas, donner des consignes, parler des traditions culinaires.
- **Mots-clés** : la receta, los ingredientes, picar, cortar, pelar, freír, hervir, hornear, mezclar, batir, agregar, la olla, la sartén, el horno, la estufa, la licuadora, una pizca, una taza, una cucharada, la masa, el maíz, los tamales, las arepas, las empanadas, a fuego lento.
- **Grammaire** : l'impératif complet (tú, usted, ustedes ; affirmatif et négatif ; avec pronoms : pélalas, no las peles), le se impersonnel (se pica la cebolla), primero / luego / una vez que, hasta que + subjonctif.
- **Prérequis** : U05, U19.
- **Jeux de rôle** :
  1. Cours de cuisine, Oaxaca — Doña Celia, cuisinière — préparer des tamales et comprendre chaque étape.
  2. Appel vidéo, Bogotá — Mariela, Vénézuélienne installée en Colombie — elle t'apprend les arepas, tu lui apprends une recette française.
  3. Concours de cuisine télévisé, Lima — Chef Ricardo, juré exigeant — présenter ton plat et ta recette.
- **Mission** : à Santiago, tu organises un dîner pour six. Tu prévois le menu (U15), tu fais les courses (U04, U06), tu expliques la recette à Benjamín qui cuisine avec toi, et tu gères un invité allergique (U16).

#### U22 · La ville et la nature
- **Je sais** comparer la ville et la campagne, parler d'environnement et proposer des solutions.
- **Mots-clés** : el medio ambiente, la contaminación, el tráfico, el trancón, el reciclaje, la basura, el plástico, la sequía, las inundaciones, el bosque, la selva, el río, el campo, el pueblo, las especies, la energía solar, el transporte público, la ciclovía, ahorrar, contaminar, proteger, desperdiciar.
- **Grammaire** : cada vez más / menos, es necesario que / hace falta que + subjonctif, para que + subjonctif, le futur simple (en 2050 habrá…), si + présent + futur.
- **Prérequis** : U19.
- **Jeux de rôle** :
  1. Réunion de quartier, Ciudad de México — Lorena, organisatrice — proposer des idées contre les déchets dans le parc.
  2. Réserve de Monteverde, Costa Rica — Esteban, guide naturaliste — comprendre la forêt de nuages et poser des questions.
  3. Débat à la radio, Santiago — Joaquín, qui défend la voiture — tu défends les transports publics.
- **Mission** : devant le conseil municipal de Cuenca, tu présentes un projet de piste cyclable : le constat (U22), une mauvaise expérience à vélo (U18), et tu réponds aux objections (U19).

#### U23 · La culture et les loisirs
- **Je sais** parler de mes goûts culturels, résumer un film ou une série, et recommander une sortie.
- **Mots-clés** : la película, la serie, el episodio, la temporada, el actor, la actriz, el director, el final, el concierto, la banda, el cantante, la cumbia, la salsa, el rock en español, el tango, el bolero, la exposición, la novela, el autor, la obra de teatro, emocionante, aburrido, la entrada.
- **Grammaire** : les relatifs (que, quien, donde, lo que, el que), le présent de narration pour une intrigue, me parece + adjectif + que + subjonctif, le superlatif en -ísimo.
- **Prérequis** : U18.
- **Jeux de rôle** :
  1. Ciné-club, Buenos Aires — Lautaro, cinéphile (voseo) — discuter d'un film argentin.
  2. Disquaire, Ciudad de México — Chava, disquaire passionné — découvrir des genres et dire ce qui te plaît.
  3. Salon du livre, Bogotá — Valentina, libraire — trouver un livre à offrir à un ami.
- **Mission** : l'« Agenda cultural » à la radio de Guadalajara, avec Fer : tu recommandes un film ou une série, tu le résumes sans dévoiler la fin, et tu organises la sortie du week-end avec des amis (U15).

#### U24 · Si je pouvais…
- **Je sais** imaginer des situations, parler de mes rêves et dire ce que je ferais si…
- **Mots-clés** : soñar, el sueño, la lotería, ganar, cambiar de vida, mudarse, dejar el trabajo, montar un negocio, quizás, tal vez, a lo mejor, en tu lugar, si fuera tú, la meta.
- **Grammaire** : le conditionnel (haría, tendría, podría), si + subjonctif imparfait + conditionnel (si tuviera tiempo, viajaría), le subjonctif imparfait en -ra, quizás + subjonctif.
- **Prérequis** : U19, U22.
- **Jeux de rôle** :
  1. Jeu radio, Caracas — Yorman, animateur — « ¿Y si ganaras la lotería? ».
  2. Bilan professionnel, Bogotá — Paula, coach — imaginer d'autres vies professionnelles.
  3. Ami, Asunción — Iván — il pense tout quitter pour ouvrir un hostal : en tu lugar…
- **Mission** : entretien pour un programme de volontariat au Costa Rica avec Mónica Solís : ton parcours (U17), ce que tu ferais là-bas, comment tu t'organiserais (U10, U15), et des situations imaginaires (« ¿qué harías si…? »).

#### Grand projet B1 · Un mois de volontariat au Costa Rica
- **Assemble** : U17 à U24.
- **Scènes** :
  1. L'arrivée — Mónica, la coordinatrice : ton parcours et tes motivations (U17, U24).
  2. La première semaine — Mónica puis Don Rigo, le gardien : un problème de logement et de matériel à régler (U20, U10).
  3. L'atelier à l'école du village — Profe Wendy et ses élèves : expliquer le recyclage et donner des consignes (U21, U22).
- **Mission finale** : la soirée d'adieu. Tu racontes ton mois (U18), tu donnes ton avis et des conseils au prochain volontaire (U19), et tu imagines ce que tu ferais si tu restais (U24).
- **Ouvre** : l'examen de passage vers B2.

### B2.1 — Argumenter et négocier

#### U25 · Débattre
- **Je sais** défendre un point de vue avec des arguments, concéder et réfuter.
- **Mots-clés** : el argumento, la ventaja, la desventaja, a favor, en contra, en cambio, no obstante, además, incluso, es decir, o sea, en definitiva, hay que reconocer que, no es cierto que, eso depende de, el punto de vista, convencer, refutar, matizar.
- **Grammaire** : aunque + indicatif ou subjonctif, no es que + subjonctif, es cierto que… pero, a pesar de que, por mucho que + subjonctif, le subjonctif après une opinion niée (révision).
- **Prérequis** : U19, U22.
- **Jeux de rôle** (en mode débat) :
  1. Plateau télé, Bogotá — Catalina, présentatrice — faut-il fermer le centre-ville aux carros ?
  2. Assemblée étudiante, Ciudad de México — Emiliano — faut-il des cours obligatoires en anglais à l'université ?
  3. Repas de famille, Montevideo — tío Raúl, qui contredit tout (voseo) — le télétravail, progrès ou piège ?
- **Mission** : débat public à Valparaíso sur le tourisme dans les cerros. Tu défends une position et tu réponds à trois intervenants : une habitante, un commerçant, un élu.

#### U26 · Négocier
- **Je sais** négocier un prix, un délai ou des conditions, faire une contre-proposition et conclure.
- **Mots-clés** : la oferta, la contraoferta, el descuento, el plazo, la fecha de entrega, el pedido, el contrato, la cláusula, el presupuesto, el proveedor, el pago por adelantado, a plazos, ceder, acordar, comprometerse, ponerse de acuerdo, cerrar el trato.
- **Grammaire** : le conditionnel de politesse (¿podríamos…?, me gustaría), si + subjonctif imparfait (si me hiciera un descuento, firmaría hoy), siempre que / con tal de que / a menos que + subjonctif, le futur des engagements.
- **Prérequis** : U20, U25.
- **Jeux de rôle** :
  1. ★ Visioconférence, Medellín — Andrés Restrepo, commercial charmeur et têtu — obtenir une remise et un délai pour une commande de café (scénario `negociacion-medellin`).
  2. ★ Visite d'appartement, Buenos Aires — Valeria, agente immobilière (voseo) — négocier le loyer, la garantie et la date (scénario `alquiler-buenos-aires`).
  3. Garage, Monterrey — Don Rubén, mécanicien — le devis de réparation du carro est trop cher.
- **Mission** : au salon de l'artisanat de Lima, tu achètes pour une boutique française. Tu négocies avec deux fournisseurs, Norma (textiles d'alpaga, Arequipa) et Julio (céramique, Chulucanas), tu compares, et tu conclus le meilleur accord.

#### U27 · Rapporter des paroles
- **Je sais** rapporter ce que quelqu'un a dit, demandé ou conseillé, et transmettre un message.
- **Mots-clés** : decir, contar, preguntar, pedir, explicar, comentar, avisar, prometer, sugerir, advertir, quejarse, el mensaje, el recado, el audio, el chisme, el rumor, según, al parecer, por lo visto.
- **Grammaire** : le discours indirect (dijo que…, me preguntó si…, me pidió que + subjonctif imparfait), la concordance des temps, le changement des repères (hoy → ese día, mañana → al día siguiente).
- **Prérequis** : U18, U24.
- **Jeux de rôle** :
  1. Réception d'hôtel, Cartagena — Yesenia, réceptionniste — transmettre à un client les messages reçus pendant son absence.
  2. Bureau, Ciudad de México — Lalo, collègue curieux — il veut savoir ce que la cheffe a dit à la réunion.
  3. Chambre d'hôpital, Santiago — ton ami Nicolás — il veut savoir ce qu'a dit le médecin (U16).
- **Mission** : à Quito, tu as vu un accrochage entre deux carros. Au poste de police, l'agente Salazar te demande ce qui s'est passé et ce que chacun a dit (U18, U27), puis ce que tu aurais fait à leur place (U24).

#### U28 · L'actualité et les médias
- **Je sais** résumer une nouvelle, réagir à l'actualité, et parler des réseaux sociaux et des fausses informations.
- **Mots-clés** : la noticia, el titular, el periódico, el noticiero, la prensa, el periodista, las redes sociales, la publicación, el seguidor, compartir, viral, las noticias falsas, la fuente, la encuesta, la economía, la inflación, el paro, la marcha, el gobierno, el ciudadano.
- **Grammaire** : la voix passive (fue aprobado), se dice que / se publicó, le conditionnel de la rumeur (según la prensa, habría…), es posible que / puede que + subjonctif.
- **Prérequis** : U25, U27.
- **Jeux de rôle** :
  1. Rédaction d'un journal, Lima — Mariana, rédactrice en chef — proposer et résumer une nouvelle locale.
  2. Café, Buenos Aires — Don Osvaldo (voseo) — il commente l'actualité économique, tu réagis.
  3. Atelier de vérification, Bogotá — Sergio, professeur de journalisme — analyser une information virale.
- **Mission** : tu présentes le court journal de 8 h à la radio de l'université de Guadalajara : trois nouvelles de ton choix, puis une interview en direct où l'animatrice te pose des questions et des objections (U25).

#### Projet d'étape B2.1 · La coopérative de café
- **Assemble** : U25 à U28.
- **Scènes** :
  1. Une finca du Quindío — Doña Leonor, productrice : comprendre la production et ses difficultés.
  2. La négociation — Héctor, le gérant de la coopérative : prix, volume, délais (U26).
  3. Le compte rendu — Bruno, ton associé mexicain installé à Lyon, de passage à Ciudad de México : lui rapporter ce qui a été dit (U27).
- **Mission finale** : devant le comité de la coopérative, tu défends le projet d'importation (U25), tu négocies les dernières conditions (U26) et tu réponds aux questions sur le marché du café (U28).

### B2.2 — Nuancer et faire face

#### U29 · Regrets et hypothèses sur le passé
- **Je sais** exprimer des regrets et des reproches, et imaginer ce qui se serait passé.
- **Mots-clés** : arrepentirse, lamentar, extrañar, la oportunidad, la decisión, el error, la casualidad, por poco, menos mal que, qué lástima que, ojalá hubiera, de haberlo sabido.
- **Grammaire** : le subjonctif plus-que-parfait (hubiera hecho), le conditionnel passé (habría hecho), si + subjonctif plus-que-parfait + conditionnel passé, ojalá + subjonctif plus-que-parfait, de + infinitif passé.
- **Prérequis** : U24, U27.
- **Jeux de rôle** :
  1. Retrouvailles, Mendoza — Florencia, ancienne colocataire (voseo) — vos choix depuis dix ans.
  2. Vol manqué, aéroport de Ciudad de México — Hugo, agent de la compagnie — « si me hubieran avisado… » : obtenir une solution.
  3. Podcast « Decisiones », Santiago — Antonia, animatrice — raconter un tournant de ta vie.
- **Mission** : à Cartagena, quinze ans après un échange universitaire. Tu racontes ton parcours (U18), tu rapportes ce que sont devenus les autres (U27), tu parles de tes regrets (U29) et de tes projets (U24).

#### U30 · Le monde professionnel
- **Je sais** animer une réunion, présenter un projet et adapter mon registre (formel ou familier, usted, tú ou vos).
- **Mots-clés** : la junta, el orden del día, el acta, el objetivo, los resultados, la propuesta, el presupuesto, el cliente, el equipo, delegar, coordinar, plantear, en cuanto a, cabe destacar, a continuación, para concluir, le agradecería, quedo atento.
- **Grammaire** : les registres (usted, ustedes), le conditionnel de politesse, le subjonctif dans les relatives (busco a alguien que sepa…), les connecteurs du discours, la nominalisation.
- **Prérequis** : U17, U26.
- **Jeux de rôle** :
  1. Réunion en visio Bogotá–Lima — Natalia, coordinatrice — présenter l'état d'un projet en retard.
  2. Recrutement, Ciudad de México — Iván, candidat — c'est toi qui fais passer l'entretien.
  3. Visite client, Santiago — el señor Cristóbal Errázuriz, client formel et exigeant — rassurer et proposer.
- **Mission** : le pitch d'une jeune entreprise devant le jury d'un incubateur de Medellín : trois jurés, des objections, une négociation (U25, U26).

#### U31 · Identité et société
- **Je sais** discuter de questions de société (langues, traditions, migrations, inégalités) en nuançant et avec respect.
- **Mots-clés** : la identidad, las raíces, la tradición, la costumbre, la herencia, los pueblos originarios, el quechua, el náhuatl, el guaraní, el kichwa, la migración, la diáspora, la diversidad, la desigualdad, los derechos, la generación, la brecha, la integración, el prejuicio, el estereotipo.
- **Grammaire** : le subjonctif après un sentiment (me sorprende que, me molesta que), lo + adjectif (lo curioso es que…), por et para avancés, la nuance (en cierto modo, hasta cierto punto).
- **Prérequis** : U25, U28.
- **Jeux de rôle** :
  1. Café, Asunción — Rocío, professeure bilingue — la place du guaraní dans la vie de tous les jours au Paraguay.
  2. Centre culturel, Ciudad de México — Daniel, Vénézuélien qui enseigne le cuatro et joue dans un groupe de joropo et son jarocho — son parcours et son regard sur son pays d'accueil.
  3. Repas de famille, San Juan de Porto Rico — Abuela Nilda — l'identité portoricaine, l'espagnol et l'anglais.
- **Mission** : une table ronde à Quito sur « les langues originaires à l'école » : une professeure kichwa, un parent d'élève et un élu. Tu argumentes en nuançant (U25), tu rapportes leurs positions (U27) et tu imagines d'autres choix (U29).

#### U32 · L'imprévu et les démarches
- **Je sais** gérer une situation imprévue et complexe (démarches, assurance, papiers perdus, urgence) en restant clair et ferme.
- **Mots-clés** : el trámite, la ventanilla, el formulario, la cédula, el pasaporte, el consulado, la denuncia, el seguro, la póliza, la cobertura, el reembolso, la multa, el plazo, el sello, la fila, el turno, tramitar, exigir, apelar.
- **Grammaire** : synthèse du subjonctif (para que, antes de que, en cuanto + subjonctif), la voix passive, le conditionnel, le discours indirect, le registre formel.
- **Prérequis** : U27, U30.
- **Jeux de rôle** :
  1. Service des étrangers, Bogotá — Diana, fonctionnaire — renouveler ton visa ; il manque un document.
  2. Assurance après un accrochage, Mendoza — Gustavo, expert (voseo) — faire reconnaître les dégâts.
  3. Dégât des eaux, Ciudad de Panamá — Iris, administratrice de l'immeuble, et le plombier — obtenir une intervention aujourd'hui.
- **Mission** : à Ciudad de México, on t'a volé ton portefeuille et tes papiers la veille d'un vol. Tu portes plainte en rapportant les faits (U27), tu fais bloquer ta carte à la banque (U20), tu négocies avec la compagnie aérienne (U26), et tu appelles un ami pour réorganiser le voyage (U29).

#### Grand projet B2 · Un festival de cinéma latino-américain
- **Assemble** : U25 à U32.
- **Scènes** :
  1. Les droits du film d'ouverture — Paula, productrice à Buenos Aires (voseo) : négocier (U26).
  2. La réunion d'équipe — l'équipe de Bogotá : budget, planning et un imprévu de dernière minute (U30, U32).
  3. L'interview — une journaliste de radio de Ciudad de México : le sens du festival, la diversité des cinémas latino-américains (U28, U31).
- **Mission finale** : la soirée de clôture. Tu fais un discours (U30), tu réponds aux critiques d'un journaliste (U25), tu rapportes ce qu'ont dit les invités (U27), et tu imagines ce que tu changerais pour la prochaine édition (U29).
- **Ouvre** : l'examen de passage vers C1.

### C1 (ébauche)
- **C1.1** : U33 Nuancer finement (no es que, por mucho que, a no ser que) · U34 Jouer avec les registres et les parlers régionaux (voseo, chilenismos, modismos mexicains et caribéens) · U35 Faire un exposé structuré · U36 Les grands débats (éthique, technologie, travail).
  Projet d'étape : animer une émission de radio d'une heure à Santiago.
- **C1.2** : U37 Négociation et conflits professionnels · U38 Littérature et histoire latino-américaines · U39 Comprendre l'oral rapide (radio, séries, accents) · U40 L'humour, les doubles sens et les refranes.
  Grand projet C1 : donner une conférence suivie d'un débat à l'Université de Buenos Aires.

## 3. Comment on choisit le contenu d'un appel

### Les quatre sortes d'appels du programme

| Sorte | Quand | Durée | Bloc du tuteur (`prompts/04_tutor.md`) | Variables remplies |
|---|---|---|---|---|
| **Leçon** | 1er appel d'une unité | ~8 min | `skill` (competencia = titre de l'unité, descripcion = « je sais », estructuras = grammaire) | `{{tema}}` = thème de l'unité ; `{{vocabulario}}` = les 8 à 10 mots essentiels ; `{{repasos}}` |
| **Jeu de rôle** | appels suivants de l'unité | ~8 à 10 min | `roleplay` + bloc personnage | personnage, situación, meta, complicaciones ; `{{tema}}` ; `{{vocabulario}}` = les mots visés par ce jeu de rôle ; `{{repasos}}` |
| **Mission** | fin d'unité ou de projet | ~12 à 15 min | `roleplay` + bloc personnage | `{{mision}}` = les objectifs à remplir, en espagnol ; `{{tema}}` ; `{{vocabulario}}` ; `{{repasos}}` |
| **Révision d'unité** | une unité validée revient | ~6 à 8 min | `roleplay` avec un jeu de rôle de l'ancienne unité (ou sa mission, si l'élève la rejoue) | `{{vocabulario}}` = mots visés de ce jeu de rôle ; `{{repasos}}` = les cartes dues (mots et erreurs) |

`{{vocabulario}}` n'existe pas encore dans `prompts/04_tutor.md` : la variable y sera ajoutée en T09 (et vérifiée par les jeux de test). En attendant, le plan la fournit à part (`CallPlan.vocabulario` et `CallPlan.vocabulary`).

Le mode conversation libre et la « révision express » de l'écran Révisions restent disponibles à côté du programme. Ils ne font pas avancer l'unité, mais leurs révisions sont comptées.

### La règle, dans l'ordre (la première qui s'applique gagne)

1. **L'élève a choisi** (une unité ouverte, un jeu de rôle, ou « rejouer la mission ») → on fait ce qu'il a choisi.
2. **Révision d'unité** : si au moins une unité validée a sa révision due, et qu'aucun des 3 derniers appels n'était une révision d'unité → révision de l'unité la plus en retard. Cela fait au plus 1 appel sur 4 en révision, tant qu'il reste des unités à apprendre. Quand toutes les unités du niveau sont validées (en attendant l'examen de passage), ou à la fin du programme, il ne reste que des révisions : celle dont l'échéance est la plus proche.
3. **Sinon, l'unité en cours avance** :
   - pas encore de leçon → **leçon** ;
   - leçon faite → **jeu de rôle** suivant ;
   - la **mission** s'ouvre quand la leçon est faite, qu'au moins 2 jeux de rôle sont faits, et que la moyenne des 2 derniers appels de l'unité atteint au moins **12/20** (le seuil « niveau maîtrisé » déjà utilisé par les notes) ;
   - garde-fou : après 6 jeux de rôle, la mission est proposée quand même (dès que le dernier appel est un jeu de rôle), pour ne pas tourner en rond. Il passe **avant** la leçon de reprise. Au garde-fou, la note seule compte : la mission valide l'unité dès 10/20, même si l'évaluateur répond `mision_cumplida = false`, et l'unité revient très vite en révision (note AGAIN) ;
   - si les 2 derniers appels de l'unité sont sous **10/20** → on refait une **leçon de reprise** (plus lente), puis les jeux de rôle reprennent.
4. **Mission réussie** (note ≥ 12/20, et l'évaluateur ne dit pas `mision_cumplida = false`) → l'unité est **validée** et l'unité suivante s'ouvre : la première, dans l'ordre du programme, dont les prérequis sont validés. **Mission ratée** → un jeu de rôle ; puis, si les 2 derniers appels sont sous 10/20, la leçon de reprise, sinon une nouvelle tentative. Après 2 missions ratées depuis la dernière leçon → leçon de reprise. Un élève qui rate tout tourne donc entre leçon de reprise, jeu de rôle et mission, jamais entre mission et jeu de rôle seuls.
5. **Projets** : pas de leçon ; les 3 scènes dans l'ordre, puis la mission finale, validée comme une mission d'unité. Une scène sous 10/20 est rejouée une fois, juste après la scène suivante ; la 3e n'est pas rejouée, la mission la reprend.
6. **Replis** : `plan_next_call` ne lève jamais d'exception pour un état valide. Si aucune unité n'est ouverte ni révisable (élève placé au-delà des données, en C1 par ex., où tout est acquis sans carte de révision) → révision d'une unité acquise, la moins récemment jouée. En dernier recours (programme vide) → **conversation libre** (sorte d'appel `free`, bloc `free` du tuteur). Seul un choix impossible de l'élève (unité fermée, jeu de rôle inconnu) est refusé.

**Choix du jeu de rôle** : on prend, dans l'ordre de la liste de l'unité, le moins joué, sans jamais reprendre celui de l'appel précédent (même pour une révision). Il n'y a pas de tirage au hasard : à état égal et à date égale, on obtient le même plan.

### Combien d'appels par unité ?

| Élève | Déroulé d'une unité | Appels |
|---|---|---|
| bonnes notes (≥ 12) | leçon, jeu de rôle 1, jeu de rôle 2, mission | 4 |
| notes moyennes | leçon, 3 jeux de rôle, mission | 5 |
| en difficulté (< 10) | leçon, 2 jeux de rôle, leçon de reprise, 2 ou 3 jeux de rôle, mission | 7 ou plus |

Avec un appel par jour et les révisions (1 sur 4 au plus), un sous-niveau (4 unités et un projet) prend environ 20 à 30 appels, soit à peu près un mois. Le parcours de A1.1 à B2.2 prend donc environ 8 mois.

### Les révisions espacées : deux échelles

- **Les mots et les erreurs** (ce qui existe déjà dans `app/srs`) :
  - à la fin de la première leçon, les 8 à 12 mots essentiels de l'unité deviennent des cartes de vocabulaire FSRS (`new_vocab_card`) ;
  - les erreurs relevées par le correcteur restent des cartes d'erreur, comme aujourd'hui ;
  - à chaque appel, `pick_for_call` choisit jusqu'à 3 cartes dues, qui vont dans `{{repasos}}` ; l'écran Révisions les montre aussi.
- **Les unités** (nouveau) :
  - chaque unité validée reçoit une carte FSRS « unité », rangée dans la table d'avancement (pas dans la table des révisions, pour ne pas encombrer l'écran Révisions) ;
  - la première note vient de la mission (≥ 14/20 → GOOD, de 12 à 14 → HARD) ; ensuite, après chaque révision d'unité : ≥ 14/20 → GOOD, de 10 à 14 → HARD, < 10 → AGAIN ;
  - la carte « unité » n'a pas d'étapes de quelques minutes : une unité revient au plus tôt le lendemain. Avec les paramètres par défaut de FSRS, une unité réussie à la mission (GOOD) revient 2 jours plus tard, puis environ 11 jours après une bonne révision, puis des semaines, puis des mois. Une unité ratée en révision revient le lendemain.

### L'élève choisit lui-même
- **Écran Parcours** : toute unité ouverte (prérequis validés) ou déjà validée peut être lancée. Une unité ouverte reprend où elle en était ; une unité validée lance une révision d'unité, avec un jeu de rôle au choix.
- **« Rejouer la mission »** sur une unité validée : la note met à jour la carte de l'unité, comme une révision.
- Les unités du niveau CECR suivant restent fermées tant que l'examen de passage n'est pas réussi.

### Exemple : un élève qui a de bonnes notes, à partir de zéro
| Appel | Contenu |
|---|---|
| 1 | U01, leçon |
| 2 | U01, jeu de rôle 1 (aéroport de Bogotá) |
| 3 | U01, jeu de rôle 2 (cours de salsa à Cali) |
| 4 | U01, mission (école de langues à Oaxaca) → U01 validée |
| 5 | U02, leçon |
| 6 | révision de U01, due 2 jours après la mission (jeu de rôle 3 : coworking à Ciudad de México) |
| 7 | U02, jeu de rôle 1 (Doña Gloria à Medellín) |
| 8 | U02, jeu de rôle 2 (Josefa à Santiago) |
| 9 | U02, mission (l'album photo à Arequipa) → U02 validée |
| 10 | U03, leçon |

Ce tableau est calculé par le vrai code : `python scripts/curriculum_check.py` affiche les 10 premiers appels d'un bon élève et d'un élève en difficulté.

## 4. Les liens avec l'existant

Rien n'est modifié par T13. Voici ce que propose le programme ; le branchement se fera en T09.

| Existant | Ce que devient l'existant |
|---|---|
| **`GET /api/skills-tree`** : 19 compétences A1 → C2 (`app/db/catalog.py`) | **Remplacé par les unités, sans changer le contrat** : chaque unité et chaque projet devient un `SkillNode` (id = id de l'unité, title, description_fr = « je sais… », structures = grammaire), rangé sous son niveau CECR. `state` : `locked` (prérequis manquants ou niveau pas atteint), `in_progress` (ouverte), `validated` (mission réussie). `mastery` : leçon faite 20 %, chaque jeu de rôle ≥ 12/20 + 20 % (jusqu'à 60 %), mission réussie 100 %. Les 19 compétences actuelles se retrouvent dans les unités (a1-presentarse → U01, a1-pedir → U04 à U06, a1-rutina → U07, a2-pasado → U12, a2-describir → U14, a2-planes → U15, a2-gustos → U05, b1-recuerdo → U18, b1-opinion et b1-consejos → U19, b1-hipotesis → U24, b2-argumentar → U25, b2-estilo-indirecto → U27, b2-hipotesis-pasado → U29, et les compétences C1 et C2 → l'ébauche C1). « Travailler cette compétence en appel » (`skillId` dans `POST /api/call/start`) lance l'unité. |
| **`GET /api/scenarios`** : 8 scénarios | **Gardés et intégrés** : les 8 scénarios sont réutilisés tels quels comme jeux de rôle d'unités (marqués ★). La galerie Scénarios peut montrer en plus tous les jeux de rôle des unités ouvertes : ils ont exactement la forme d'un `Scenario` (personnage, situación, meta, complicaciones, pays, ville, niveau). |
| **Niveaux CECR A1.1 → C2.2 et la règle des 12/20** | **Inchangés.** Le niveau reste calculé par l'évaluateur et ne monte que par l'examen de passage. Le programme ne change pas le niveau : il choisit le contenu. Il réutilise les seuils existants : 12/20 = maîtrisé (ouverture et réussite de la mission), et le seuil de 10/20 pour la leçon de reprise. |
| **Examen de passage** (`exam_unlock` dans `app/grading/scoring.py`) | **Inchangé, et enfin alimenté** : la condition « Compétences du parcours validées » (`path_skills_validated`) devient « toutes les unités et le grand projet du niveau CECR actuel sont validés ». La condition « moyenne ≥ 14/20 sur les 5 derniers appels » ne change pas. Après un examen réussi, les unités du niveau suivant s'ouvrent. |
| **Examen de départ** (T08) | Il place l'élève : les unités des sous-niveaux en dessous du niveau obtenu sont marquées « acquises » (validées, sans révision programmée, rejouables). Le programme commence à la première unité du sous-niveau obtenu. |
| **`app/srs`** (FSRS, `pick_for_call`, `repasos`, `recurrent_errors`) | **Réutilisé** : vocabulaire des unités en cartes FSRS, `{{repasos}}` et `{{errores_recurrentes}}` comme aujourd'hui. Seule nouveauté : la carte « unité », rangée à part. |
| **Mission du jour** (`dailyMission` du profil, `mision_cumplida` de l'évaluateur) | La mission du jour devient la prochaine mission ou le prochain objectif du programme (« Valider l'unité U04 : les fruits et le marché »). |

### Décisions prises à la validation (18/12/2026)
1. **Le rythme** convient : 4 unités par sous-niveau, 4 à 5 appels par unité.
2. **L'ordre** convient : gustar dès A1, le passé en A2.1.
3. **Le voseo** à partir de A2.2 ; avant, les personnages argentins et uruguayens disent tú.
4. **Les révisions d'unité** : au plus 1 appel sur 4.
5. **Le vocabulaire visé** est un champ séparé du plan (`vocabulario`, une chaîne prête pour le prompt, plus la liste) ; la variable `{{vocabulario}}` sera ajoutée au prompt du tuteur en T09.
6. **Le type de session** (`SessionMode`, gelé) ne change pas : le plan porte sa propre sorte d'appel (`lesson`, `roleplay`, `mission`, `unit_review`, et `free` pour la conversation libre de dernier recours). Correspondance proposée, à trancher en T09 : la leçon utilise le bloc `skill` du tuteur, tout le reste le bloc `roleplay` (et `SessionMode` « roleplay »).

## 5. Le code (pour T09)

- `data/curriculum/a1_1.json` … `b2_2.json` : les unités, chacune avec son vocabulaire (espagnol, français, mots essentiels avec un exemple), ses jeux de rôle complets (personnage, situation, but, complications, mots visés) et sa mission (objectifs). Les jeux de rôle marqués ★ reprennent un scénario du catalogue (`scenario_id`).
- `app/curriculum/validation.py` : `load_curriculum()` lit et valide tout (prérequis sans cycle, identifiants uniques, au moins 3 jeux de rôle, mots visés existants, voix connues, voix nationale seulement pour un personnage de ce pays (es-MX pour le Mexique, es-AR pour l'Argentine et l'Uruguay… ; es-LA-neutral-1 ailleurs), voseo pas avant A2.2 (ni personnage marqué, ni forme de voseo dans les textes), id de jeu de rôle jamais égal à un id d'unité, aucune forme d'Espagne). `python -m app.curriculum.validation` affiche les problèmes.
- `app/curriculum/planner.py` : `plan_next_call(state, now, choice=None) -> CallPlan` (pur et déterministe) et `record_call(state, plan, grade20, now, mission_done=…) -> CallUpdate` ; `apply_placement` après l'examen de départ ; `exam_ready` pour la condition « Compétences du parcours validées ».
- `app/curriculum/store.py` : lecture et écriture de l'avancement (migration V3 : tables `curriculum_calls` et `curriculum_units`).
- `app/curriculum/bridge.py` : les unités en `SkillNode` (parcours) et les jeux de rôle en `Scenario`, sans changer le contrat d'API.
