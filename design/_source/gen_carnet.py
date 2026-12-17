from pathlib import Path
w=[.2,.2,.2,.15,.1,.15]
rows=[
 ("mer. 16 déc.","Conversation libre",None,"12 min 40",(14.0,13.0,11.0,14.0,12.0,16.5)),
 ("mar. 15 déc.","Jeu de rôle","Taquería à Mexico","15 min 05",(13.0,11.5,10.0,13.5,12.5,14.0)),
 ("lun. 14 déc.","Révision ciblée","ser / estar","3 min 10",(12.0,10.0,12.5,11.0,12.0,12.0)),
 ("dim. 13 déc.","Débat","Le télétravail","14 min 20",(12.5,10.5,9.5,12.0,11.5,13.5)),
 ("sam. 12 déc.","Conversation libre",None,"10 min 15",(13.5,11.0,10.5,12.5,12.0,13.0)),
 ("ven. 11 déc.","Jeu de rôle","Taxi à Bogotá","11 min 50",(11.0,9.0,8.5,11.0,11.5,12.0)),
 ("jeu. 10 déc.","Conversation libre",None,"9 min 30",(14.0,10.0,7.5,12.0,12.5,12.5)),
 ("mar. 8 déc.","Examen de départ","Résultat B1.1","21 min 00",(13.0,11.5,11.0,12.5,12.0,13.0)),
]
def fr(v): return f"{v:.1f}".replace(".",",")
def chip(v):
    if v<8: c="g-rouge"
    elif v<12: c="g-orange"
    elif v<16: c="g-vert"
    else: return f'<span class="g g-top">{fr(v)} [[i:star]]</span>'
    return f'<span class="g {c}">{fr(v)}</span>'
body=[]
for d,mode,sub,dur,s in rows:
    g=round(sum(a*b for a,b in zip(w,s)),1)
    modecell=f'<span class="mode">{mode}</span>'+(f'<span class="sub">{sub}</span>' if sub else "")
    exam=' class="is-exam"' if mode.startswith("Examen") else ""
    cells="".join(f'<td class="c">{chip(v)}</td>' for v in s)
    body.append(f'<tr{exam}><th scope="row"><a href="#">{d}</a></th><td>{modecell}</td><td class="num">{dur}</td><td class="c strong">{chip(g)}</td>{cells}</tr>')
avg=[sum(r[4][i] for r in rows)/len(rows) for i in range(6)]
gavg=sum(round(sum(a*b for a,b in zip(w,r[4])),1) for r in rows)/len(rows)
foot='<tr><th scope="row">Moyenne</th><td>8 séances</td><td class="num">1 h 38</td><td class="c">'+chip(round(gavg,1))+'</td>'+"".join(f'<td class="c">{chip(round(v,1))}</td>' for v in avg)+'</tr>'
src=Path(__file__).parent/"src"/"carnet.tpl.html"
out=src.read_text(encoding="utf-8").replace("%ROWS%","\n".join(body)).replace("%FOOT%",foot)
(Path(__file__).parent/"src"/"carnet.html").write_text(out,encoding="utf-8")
print("ok", round(gavg,2))
