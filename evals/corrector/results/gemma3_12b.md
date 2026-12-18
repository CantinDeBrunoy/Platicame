## Correcteur — gemma3:12b (avec LanguageTool)

- Phrases : 129 (32 sans erreur) ; échecs du LLM : 0
- **Précision : 0.90** (56/62 cartes justes)
- **Rappel : 0.55** (56/101 erreurs trouvées)
- **Fausses alertes sur les phrases correctes : 0.0%** (0/32)
- Catégorie juste parmi les cartes justes : 29/56
- Corrections douteuses (écartées par la revérification LanguageTool) : 0
- **Latence moyenne : 3.32 s** par phrase (médiane 3.46 s, max 8.40 s ; dont LanguageTool 26 ms en moyenne)

| Catégorie | Précision | Cartes | Rappel | Attendues | Douteuses |
|---|---|---|---|---|---|
| ser_estar |  1.00 | 3/3 |  0.40 | 2/5 | 0 |
| por_para |   -   | 0/0 |  0.75 | 3/4 | 0 |
| preterito_imperfecto |  0.83 | 5/6 |  0.60 | 3/5 | 0 |
| preterito_perfecto |  0.67 | 4/6 |  1.00 | 4/4 | 0 |
| subjuntivo |  1.00 | 7/7 |  0.67 | 4/6 | 0 |
| condicional |  1.00 | 1/1 |  1.00 | 4/4 | 0 |
| conjugacion |  1.00 | 3/3 |  0.80 | 4/5 | 0 |
| concordancia |  1.00 | 3/3 |  1.00 | 5/5 | 0 |
| articulos |  1.00 | 3/3 |  0.25 | 1/4 | 0 |
| preposiciones |  1.00 | 5/5 |  0.40 | 2/5 | 0 |
| pronombres |  1.00 | 2/2 |  0.50 | 2/4 | 0 |
| gustar |  1.00 | 2/2 |  1.00 | 4/4 | 0 |
| imperativo |  1.00 | 1/1 |  0.50 | 2/4 | 0 |
| orden_palabras |  0.67 | 2/3 |  0.67 | 2/3 | 0 |
| falsos_amigos |  1.00 | 3/3 |  0.50 | 2/4 | 0 |
| galicismo |  0.83 | 5/6 |  0.50 | 3/6 | 0 |
| lexico_impreciso |  1.00 | 4/4 |  0.33 | 1/3 | 0 |
| registro |   -   | 0/0 |  1.00 | 3/3 | 0 |
| uso_frances |  0.75 | 3/4 |  0.50 | 2/4 | 0 |
| variante_espana |   -   | 0/0 |  0.00 | 0/16 | 0 |
| otro |   -   | 0/0 |  1.00 | 3/3 | 0 |
| **total** |  0.90 | 56/62 |  0.55 | 56/101 | 0 |

### Fausses corrections

- « Ayer cogí el autobús para ir al centro. » : « Ayer cogí » → « Ayer tomé » (galicismo)
- « ¿Vosotros vais a venir a la fiesta el sábado? » : « Vosotros vais a venir a la fiesta el sábado » → « ¿Ustedes van a venir a la fiesta el sábado? » (uso_frances)
- « Esta mañana he ido al gimnasio con un amigo y estoy muerto. » : « Esta mañana he ido » → « Esta mañana fui » (preterito_perfecto)
- « Esta tarde he visto a Laura en el centro y me ha contado que se casa. » : « Esta tarde he visto » → « Esta tarde vi » (preterito_perfecto)
- « Ayer me dijo que vendrá hoy, pero no vino. » : « no vino » → « no venía » (preterito_imperfecto)
- « Pues mira, güey, necesito el trabajo porque me interesa mucho el sector. » : « necesito el trabajo porque me interesa mucho el sector » → « necesito el trabajo porque el sector me interesa mucho » (orden_palabras)

### Erreurs manquées

- « Ayer cogí el autobús para ir al centro. » : « cogí » (variante_espana)
- « Mi ordenador es muy viejo y va muy lento. » : « ordenador » (variante_espana)
- « ¿Vosotros vais a venir a la fiesta el sábado? » : « Vosotros vais » (variante_espana)
- « Esta mañana he ido al gimnasio con un amigo y estoy muerto. » : « he ido » (variante_espana)
- « Vale, entonces nos vemos a las ocho delante del cine. » : « Vale » (variante_espana)
- « Perdí mi móvil en el metro y no lo encontré. » : « móvil » (variante_espana)
- « Quiero comprarme un coche nuevo, pero es muy caro. » : « coche » (variante_espana)
- « Alquilé un piso pequeño cerca de la universidad. » : « piso » (variante_espana)
- « Tengo que conducir dos horas para ir al trabajo. » : « conducir » (variante_espana)
- « Fuimos a la playa y bebimos zumo de naranja. » : « zumo » (variante_espana)
- « Mis amigos son muy majos, te van a caer bien. » : « majos » (variante_espana)
- « Vale, pero tenéis que traer algo de beber. » : « Vale » (variante_espana)
- « Vale, pero tenéis que traer algo de beber. » : « tenéis » (variante_espana)
- « Esta tarde he visto a Laura en el centro y me ha contado que se casa. » : « he visto » (variante_espana)
- « Esta tarde he visto a Laura en el centro y me ha contado que se casa. » : « me ha contado » (variante_espana)
- « Mi ordenador es roto desde ayer. » : « ordenador » (variante_espana)
- « Hoy soy muy nervioso porque tengo una entrevista de trabajo. » : « soy muy nervioso » (ser_estar)
- « Mi hermana es embarazada de seis meses. » : « es embarazada » (ser_estar)
- « La reunión está en la sala tres a las diez. » : « está en la sala » (ser_estar)
- « Estudio español por poder trabajar en México. » : « por poder » (por_para)
- « Cuando fui pequeño, vivía en un pueblo cerca de Grenoble. » : « Cuando fui pequeño » (preterito_imperfecto)
- « La casa de mis abuelos fue grande y tuvo un jardín enorme. » : « fue grande » (preterito_imperfecto)
- « No pienso que es una buena solución. » : « no pienso que es » (subjuntivo)
- « Te llamo en cuanto llego a casa. » : « en cuanto llego » (subjuntivo)
- « Ellos no podieron venir a la reunión. » : « podieron » (conjugacion)
- « Mi hermano es un médico en un hospital de Lille. » : « es un médico » (articulos)
- « Me duele mi cabeza desde esta mañana. » : « Me duele mi cabeza » (articulos)
- « El próximo año quiero ser un traductor. » : « ser un traductor » (articulos)
- « Pienso mucho de mi familia cuando estoy lejos. » : « Pienso mucho de » (preposiciones)
- « Visité mis abuelos el fin de semana. » : « Visité mis abuelos » (preposiciones)
- « Soñé de ti anoche. » : « Soñé de ti » (preposiciones)
- « Me levanto a las siete y ducho rápido. » : « y ducho » (pronombres)
- « Compré un regalo para mi mamá y voy a darle mañana. » : « voy a darle » (pronombres)
- « No hablas tan rápido, por favor, no entiendo. » : « No hablas » (imperativo)
- « Profe, repetes la pregunta, por favor. » : « repetes » (imperativo)
- « Es una película muy buena, la mejor que he jamás visto. » : « he jamás visto » (orden_palabras)
- « Quiero quitar mi trabajo porque no me gusta. » : « quitar mi trabajo » (falsos_amigos)
- « Mis parientes viven en Burdeos, mi papá es profesor y mi mamá es enfermera. » : « Mis parientes » (falsos_amigos)
- « Ahora estoy en tren de preparar la cena. » : « estoy en tren de preparar » (galicismo)
- « Me hice mal en la rodilla jugando fútbol. » : « Me hice mal en la rodilla » (galicismo)
- « Al nivel de la comida, prefiero la comida peruana. » : « Al nivel de la comida » (galicismo)
- « Voy a hacer una carta a mi abuela para su cumpleaños. » : « hacer una carta » (lexico_impreciso)
- « Te voy a decir una historia muy divertida. » : « decir una historia » (lexico_impreciso)
- « Mi hermano trabaja como plombier en Lyon. » : « plombier » (uso_frances)
- « Tengo que ir al pressing para recoger mi chaqueta. » : « pressing » (uso_frances)
