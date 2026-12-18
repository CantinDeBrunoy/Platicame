## Correcteur — qwen3:14b (avec LanguageTool)

> **Scores optimistes.** Le prompt `prompts/05_corrector.md` (v4) et le lexique du garde-fou des formes d'Espagne (`app/corrector/spain.py`) ont été réglés sur ce même jeu de test : ces chiffres surestiment la qualité sur des phrases nouvelles. Une partie mise de côté, jamais vue pendant les réglages, reste à créer.
>
> Chiffres mesurés avant l'ajout du garde-fou des formes d'Espagne : à relancer.

- Phrases : 129 (32 sans erreur) ; échecs du LLM : 2
- **Précision : 0.91** (62/68 cartes justes)
- **Rappel : 0.59** (60/101 erreurs trouvées)
- **Fausses alertes sur les phrases correctes : 6.2%** (2/32)
- Catégorie juste parmi les cartes justes : 43/62
- Corrections douteuses (écartées par la revérification LanguageTool) : 5
- **Latence moyenne : 26.99 s** par phrase (médiane 22.17 s, max 120.04 s ; dont LanguageTool 153 ms en moyenne)

| Catégorie | Précision | Cartes | Rappel | Attendues | Douteuses |
|---|---|---|---|---|---|
| ser_estar |  1.00 | 2/2 |  0.40 | 2/5 | 1 |
| por_para |  1.00 | 3/3 |  0.75 | 3/4 | 0 |
| preterito_imperfecto |  1.00 | 5/5 |  0.80 | 4/5 | 0 |
| preterito_perfecto |  0.80 | 4/5 |  1.00 | 4/4 | 0 |
| subjuntivo |  1.00 | 6/6 |  0.83 | 5/6 | 0 |
| condicional |   -   | 0/0 |  1.00 | 4/4 | 0 |
| conjugacion |  0.92 | 11/12 |  0.80 | 4/5 | 0 |
| concordancia |  1.00 | 8/8 |  1.00 | 5/5 | 1 |
| articulos |  1.00 | 1/1 |  0.25 | 1/4 | 0 |
| preposiciones |  1.00 | 6/6 |  0.80 | 4/5 | 1 |
| pronombres |  1.00 | 1/1 |  0.25 | 1/4 | 0 |
| gustar |  1.00 | 1/1 |  0.75 | 3/4 | 1 |
| imperativo |   -   | 0/0 |  0.75 | 3/4 | 0 |
| orden_palabras |  1.00 | 1/1 |  1.00 | 3/3 | 0 |
| falsos_amigos |  1.00 | 3/3 |  0.50 | 2/4 | 1 |
| galicismo |   -   | 0/0 |  0.33 | 2/6 | 0 |
| lexico_impreciso |  0.80 | 4/5 |  0.33 | 1/3 | 0 |
| registro |  1.00 | 1/1 |  0.33 | 1/3 | 0 |
| uso_frances |  0.50 | 1/2 |  0.50 | 2/4 | 0 |
| variante_espana |  0.67 | 4/6 |  0.25 | 4/16 | 0 |
| otro |   -   | 0/0 |  0.67 | 2/3 | 0 |
| **total** |  0.91 | 62/68 |  0.59 | 60/101 | 5 |

### Fausses corrections

- « A mi novia le encanta bailar salsa, pero a mí no se me da muy bien. » : « no se me da » → « no me da » (conjugacion)
- « Ya me di cuenta de que había olvidado las llaves en el carro. » : « carro » → « coche » (variante_espana)
- « Ayer cogí el autobús para ir al centro. » : « cogí » → « tomé » (uso_frances)
- « Alquilé un piso pequeño cerca de la universidad. » : « Alquilé » → « Alquilo » (preterito_perfecto)
- « Me levanto a las siete y ducho rápido. » : « rápido » → « rápidamente » (lexico_impreciso)
- « Tengo que ir al pressing para recoger mi chaqueta. » : « pressing » → « lavandería » (variante_espana)

### Erreurs manquées

- « Ayer cogí el autobús para ir al centro. » : « cogí » (variante_espana)
- « Esta mañana he ido al gimnasio con un amigo y estoy muerto. » : « he ido » (variante_espana)
- « Vale, entonces nos vemos a las ocho delante del cine. » : « Vale » (variante_espana)
- « Perdí mi móvil en el metro y no lo encontré. » : « móvil » (variante_espana)
- « Quiero comprarme un coche nuevo, pero es muy caro. » : « coche » (variante_espana)
- « Alquilé un piso pequeño cerca de la universidad. » : « piso » (variante_espana)
- « Tengo que conducir dos horas para ir al trabajo. » : « conducir » (variante_espana)
- « Fuimos a la playa y bebimos zumo de naranja. » : « zumo » (variante_espana)
- « Mis amigos son muy majos, te van a caer bien. » : « majos » (variante_espana)
- « Vale, pero tenéis que traer algo de beber. » : « Vale » (variante_espana)
- « Esta tarde he visto a Laura en el centro y me ha contado que se casa. » : « he visto » (variante_espana)
- « Esta tarde he visto a Laura en el centro y me ha contado que se casa. » : « me ha contado » (variante_espana)
- « Mi ordenador es roto desde ayer. » : « es roto » (ser_estar)
- « Mi hermana es embarazada de seis meses. » : « es embarazada » (ser_estar)
- « La reunión está en la sala tres a las diez. » : « está en la sala » (ser_estar)
- « Estudio español por poder trabajar en México. » : « por poder » (por_para)
- « Cuando fui pequeño, vivía en un pueblo cerca de Grenoble. » : « Cuando fui pequeño » (preterito_imperfecto)
- « Te llamo en cuanto llego a casa. » : « en cuanto llego » (subjuntivo)
- « Ellos no podieron venir a la reunión. » : « podieron » (conjugacion)
- « Mi hermano es un médico en un hospital de Lille. » : « es un médico » (articulos)
- « Me duele mi cabeza desde esta mañana. » : « Me duele mi cabeza » (articulos)
- « El próximo año quiero ser un traductor. » : « ser un traductor » (articulos)
- « Visité mis abuelos el fin de semana. » : « Visité mis abuelos » (preposiciones)
- « Mi hermano se llama Paul y yo veo a él cada semana. » : « yo veo a él » (pronombres)
- « Me levanto a las siete y ducho rápido. » : « y ducho » (pronombres)
- « Compré un regalo para mi mamá y voy a darle mañana. » : « voy a darle » (pronombres)
- « Yo encanto viajar. » : « Yo encanto » (gustar)
- « No hablas tan rápido, por favor, no entiendo. » : « No hablas » (imperativo)
- « Ayer realicé que había perdido mi cartera. » : « realicé » (falsos_amigos)
- « Mis parientes viven en Burdeos, mi papá es profesor y mi mamá es enfermera. » : « Mis parientes » (falsos_amigos)
- « Vengo de terminar mi trabajo. » : « Vengo de terminar » (galicismo)
- « Me hice mal en la rodilla jugando fútbol. » : « Me hice mal en la rodilla » (galicismo)
- « Al nivel de la comida, prefiero la comida peruana. » : « Al nivel de la comida » (galicismo)
- « En la fiesta había mucho de gente. » : « mucho de gente » (galicismo)
- « Voy a hacer una carta a mi abuela para su cumpleaños. » : « hacer una carta » (lexico_impreciso)
- « Te voy a decir una historia muy divertida. » : « decir una historia » (lexico_impreciso)
- « Pues mira, güey, necesito el trabajo porque me interesa mucho el sector. » : « Pues mira, güey » (registro)
- « Hola, ¿qué onda? Quiero abrir una cuenta. » : « ¿qué onda? » (registro)
- « Ayer compré una voiture nueva y estoy muy contento. » : « una voiture nueva » (uso_frances)
- « Tengo que ir al pressing para recoger mi chaqueta. » : « pressing » (uso_frances)
- « Cuantos más estudio, más aprendo. » : « Cuantos más estudio » (otro)
