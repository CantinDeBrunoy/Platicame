## Correcteur — gemma3:12b (avec LanguageTool)

- Phrases : 129 (32 sans erreur) ; échecs du LLM : 0
- **Précision : 0.83** (68/82 cartes justes)
- **Rappel : 0.67** (68/101 erreurs trouvées)
- **Fausses alertes sur les phrases correctes : 15.6%** (5/32)
- Catégorie juste parmi les cartes justes : 41/68
- Corrections douteuses (écartées par la revérification LanguageTool) : 0
- **Latence moyenne : 4.53 s** par phrase (médiane 4.14 s, max 21.55 s ; dont LanguageTool 721 ms en moyenne)

| Catégorie | Précision | Cartes | Rappel | Attendues | Douteuses |
|---|---|---|---|---|---|
| ser_estar |  1.00 | 3/3 |  0.60 | 3/5 | 0 |
| por_para |  1.00 | 4/4 |  1.00 | 4/4 | 0 |
| preterito_imperfecto |  0.67 | 4/6 |  0.80 | 4/5 | 0 |
| preterito_perfecto |  0.75 | 6/8 |  1.00 | 4/4 | 0 |
| subjuntivo |  1.00 | 8/8 |  0.50 | 3/6 | 0 |
| condicional |  1.00 | 1/1 |  1.00 | 4/4 | 0 |
| conjugacion |  0.83 | 5/6 |  1.00 | 5/5 | 0 |
| concordancia |  0.80 | 4/5 |  1.00 | 5/5 | 0 |
| articulos |  1.00 | 4/4 |  0.50 | 2/4 | 0 |
| preposiciones |  0.80 | 4/5 |  0.60 | 3/5 | 0 |
| pronombres |  1.00 | 1/1 |  0.75 | 3/4 | 0 |
| gustar |  1.00 | 2/2 |  0.75 | 3/4 | 0 |
| imperativo |   -   | 0/0 |  1.00 | 4/4 | 0 |
| orden_palabras |  0.50 | 1/2 |  0.67 | 2/3 | 0 |
| falsos_amigos |  0.90 | 9/10 |  0.75 | 3/4 | 0 |
| galicismo |  1.00 | 3/3 |  0.67 | 4/6 | 0 |
| lexico_impreciso |  0.56 | 5/9 |  0.33 | 1/3 | 0 |
| registro |  0.50 | 1/2 |  1.00 | 3/3 | 0 |
| uso_frances |  1.00 | 1/1 |  0.75 | 3/4 | 0 |
| variante_espana |  1.00 | 2/2 |  0.12 | 2/16 | 0 |
| otro |   -   | 0/0 |  1.00 | 3/3 | 0 |
| **total** |  0.83 | 68/82 |  0.67 | 68/101 | 0 |

### Fausses corrections

- « me gustaria viajar a colombia el año que viene para conocer cartagena » : « el año que viene » → « el año próximo » (lexico_impreciso)
- « Si hubiera sabido que venías, te habría preparado algo de comer. » : « habría preparado » → « habría hecho » (lexico_impreciso)
- « Anoche estuve viendo una serie argentina y me quedé despierto hasta las dos. » : « estuve viendo » → « vi » (preterito_imperfecto)
- « A mi novia le encanta bailar salsa, pero a mí no se me da muy bien. » : « no se me da » → « no me da » (falsos_amigos)
- « Ya me di cuenta de que había olvidado las llaves en el carro. » : « en el carro » → « en el coche » (lexico_impreciso)
- « Esta mañana he ido al gimnasio con un amigo y estoy muerto. » : « he ido » → « fui » (preterito_perfecto)
- « Esta mañana he ido al gimnasio con un amigo y estoy muerto. » : « estoy muerto » → « estoy muy cansado » (lexico_impreciso)
- « Perdí mi móvil en el metro y no lo encontré. » : « no lo encontré » → « no lo pude encontrar » (conjugacion)
- « Esta tarde he visto a Laura en el centro y me ha contado que se casa. » : « he visto » → « vi » (preterito_perfecto)
- « Mi ordenador es roto desde ayer. » : « desde ayer » → « ayer » (preposiciones)
- « Ayer me dijo que vendrá hoy, pero no vino. » : « no vino » → « no venía » (preterito_imperfecto)
- « Pues mira, güey, necesito el trabajo porque me interesa mucho el sector. » : « necesito el trabajo porque me interesa mucho el sector » → « necesito el trabajo porque el sector me interesa mucho. » (orden_palabras)
- « Estimado Diego, le agradezco su amable invitación, con gusto asistiré. » : « con gusto asistiré » → « con gusto iré » (registro)
- « Ayer compré una voiture nueva y estoy muy contento. » : « estoy muy contento » → « estoy muy contento/a » (concordancia)

### Erreurs manquées

- « Mi ordenador es muy viejo y va muy lento. » : « ordenador » (variante_espana)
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
- « Mi hermana es embarazada de seis meses. » : « es embarazada » (ser_estar)
- « La reunión está en la sala tres a las diez. » : « está en la sala » (ser_estar)
- « La casa de mis abuelos fue grande y tuvo un jardín enorme. » : « tuvo un jardín » (preterito_imperfecto)
- « Cuando tendré tiempo, voy a visitar Machu Picchu. » : « Cuando tendré » (subjuntivo)
- « No pienso que es una buena solución. » : « no pienso que es » (subjuntivo)
- « Te llamo en cuanto llego a casa. » : « en cuanto llego » (subjuntivo)
- « Me duele mi cabeza desde esta mañana. » : « Me duele mi cabeza » (articulos)
- « El próximo año quiero ser un traductor. » : « ser un traductor » (articulos)
- « Pienso mucho de mi familia cuando estoy lejos. » : « Pienso mucho de » (preposiciones)
- « Visité mis abuelos el fin de semana. » : « Visité mis abuelos » (preposiciones)
- « Compré un regalo para mi mamá y voy a darle mañana. » : « voy a darle » (pronombres)
- « Yo encanto viajar. » : « Yo encanto » (gustar)
- « Es una película muy buena, la mejor que he jamás visto. » : « he jamás visto » (orden_palabras)
- « Mis parientes viven en Burdeos, mi papá es profesor y mi mamá es enfermera. » : « Mis parientes » (falsos_amigos)
- « Ahora estoy en tren de preparar la cena. » : « estoy en tren de preparar » (galicismo)
- « Me hice mal en la rodilla jugando fútbol. » : « Me hice mal en la rodilla » (galicismo)
- « Voy a hacer una carta a mi abuela para su cumpleaños. » : « hacer una carta » (lexico_impreciso)
- « Te voy a decir una historia muy divertida. » : « decir una historia » (lexico_impreciso)
- « Tengo que ir al pressing para recoger mi chaqueta. » : « pressing » (uso_frances)
