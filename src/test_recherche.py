"""Test local de recherche E5. Depuis la racine : python src/test_recherche.py
Option --complet pour élargir le test aux passages admissibles des sept ouvrages.
Aucun appel au chatbot et aucune modification de ChromaDB ou des fichiers sources.
"""
from collections import Counter, defaultdict
from pathlib import Path
from html import escape
import argparse
import hashlib
import json
import os
import re
import sys
import unicodedata
import webbrowser

ROOT = Path(__file__).resolve().parents[1] / 'data' / 'processed'
MODEL = 'intfloat/multilingual-e5-small'
HOLD = {48,56,57,60,61,62,63,64}
SH = 'shihatah_zakat_en.pdf'
# Les identifiants servent à évaluer le classement et à constituer le jeu pilote.
# Ni l'identifiant, ni le fichier, ni le numéro de page n'entrent dans les vecteurs.
TESTS = [
    ('FR', 'Selon AAOIFI, quel est le nisab en grammes pour l’or et pour l’argent ?',
        'aaoifi_ss35_en-p10-s001'),
    ('FR', 'Que précise AAOIFI sur la durée de l’année lunaire et le passage à une année solaire pour la zakat ?',
        'aaoifi_ss35_en-p10-s002'),
    ('AR', 'إذا كانت الالتزامات الزكوية على المنشأة أكبر من أصولها الزكوية فهل تجب عليها الزكاة؟',
        'alfuzai_zakat_ar-p30-s002'),
    ('AR', 'ما تعريف شركة الملك عند الحنفية وما الاعتراض على هذا التعريف؟',
        'alfaryan_zakat_ar-p50-s001'),
    ('FR', 'Comment traiter les revenus dus quand on n’espère plus les recouvrer, puis qu’ils sont encaissés plus tard ?',
        'shihatah-p30-c05-s001'),
    ('EN', 'How are short-term investment deposits in Islamic banks assessed for alms?',
        'shihatah-p30-c06-s001'),
    ('FR', 'Quel temps fera-t-il demain à Alger ?', None),
]
TARGETS = {t for _,_,t in TESTS if t}


def read(file):
    return json.loads(file.read_text(encoding='utf-8-sig'))


def write(file, text):
    file.parent.mkdir(parents=True,exist_ok=True)
    tmp=file.with_suffix(file.suffix+'.tmp')
    tmp.write_text(text, encoding='utf-8')
    tmp.replace(file)


def load_data():
    path=ROOT/'passages_v1'/'passages.json'
    report=read(ROOT/'verification_v1'/'diagnostic.json')
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    if report['errors'] or report['passages_sha256']!=digest:
        raise ValueError('Le contrôle est en erreur ou le fichier a changé. Relance verifier_passages.py.')
    rows=read(path)
    if len(rows)!=2688 or len({r['id'] for r in rows})!=2688:
        raise ValueError('Ce test vise le jeu contrôlé de 2688 passages distincts.')
    if any(r['source']==SH and HOLD.intersection(r['pages']) for r in rows):
        raise ValueError('Une grille exclue a été réintroduite.')
    return rows,digest


def normalized(s):
    return ' '.join(unicodedata.normalize('NFC',s).split())


def prepare(rows):
    pages=defaultdict(list)
    for r in rows:
        pages[r['source'],r['page']].append(r['text'])
    # Détecter un sommaire sur la page entière pour écarter aussi les extraits
    # dont le titre se trouve seulement dans le premier passage.
    skip={
        ('zatca_zakat_en.pdf',20):'sommaire vérifié',
        ('kuwait_zakat_guide_ar.pdf',30):'introduction et dates désordonnées',
        ('aaoifi_ss35_ar.pdf',5):'négations et mots arabes mal transcrits',
    }
    for k,parts in pages.items():
        s='\n'.join(parts)
        if (re.search(r'(?im)^\s*(?:table of contents|contents|فهرس المحتويات|جدول المحتويات)\s*$',s)
            or len(re.findall(r'\.{6,}\s*\d{1,4}\b',s))>=3):
            skip.setdefault(k,'sommaire probable')
    kept={}
    apart=[]
    for r in rows:
        s=normalized(r['text'])
        reason=skip.get((r['source'],r['page']))
        if r['method']=='reviewed_table':
            reason=None
        elif not reason and re.search(r'(?<!\w)ال\s+(?=[ء-ي])',s):
            reason='article arabe isolé, négation possible'
        elif not reason and len(s)<60:
            reason='extrait court à relire'
        if reason:
            apart.append(dict(id=r['id'],motif=reason))
            continue
        # Conserver chaque provenance, même lorsque le texte est identique.
        if s not in kept:
            kept[s]={'text':s,'refs':[]}
        kept[s]['refs'].append({k:r[k] for k in ('id','source','page','pages')})
    return list(kept.values()),apart


def sample(pool,full=False):
    if full:
        return pool
    groups=defaultdict(list)
    for item in pool:
        groups[item['refs'][0]['source']].append(item)
    chosen=[]
    for name in sorted(groups):
        def order(item):
            fixed=any(ref['id'] in TARGETS or (ref['source']==SH and ref['page']==30)
                      for ref in item['refs'])
            return (not fixed,hashlib.sha256(item['text'].encode()).hexdigest())
        chosen.extend(sorted(groups[name],key=order)[:20])
    return chosen


def evaluate(items,model):
    import numpy as np
    limit=min(512,int(model.max_seq_length))
    inputs=['passage: '+item['text'] for item in items]
    questions=['query: '+q for _,q,_ in TESTS]
    def lengths(values):
        result=[]
        for a in range(0,len(values),64):
            ids=model.tokenizer(values[a:a+64],add_special_tokens=True,
                                padding=False,truncation=False,verbose=False)['input_ids']
            result.extend(map(len,ids))
        return result
    sizes=lengths(inputs)
    if max(lengths(questions))>limit:
        raise ValueError('Question trop longue pour ce modèle.')
    # Ne pas tronquer silencieusement une condition ou une formule.
    long=[r['id'] for item,n in zip(items,sizes) if n>limit for r in item['refs']]
    good=[item for item,n in zip(items,sizes) if n<=limit]
    inputs=[s for s,n in zip(inputs,sizes) if n<=limit]
    missing=TARGETS-{r['id'] for item in good for r in item['refs']}
    if missing:
        raise ValueError('Témoins absents du test : '+', '.join(sorted(missing)))
    print(f"Encodage de {len(inputs)} textes avec {MODEL}...",flush=True)
    matrix=model.encode(inputs,batch_size=8,normalize_embeddings=True,
                        convert_to_numpy=True,show_progress_bar=True)
    query=model.encode(questions,batch_size=8,normalize_embeddings=True,
                       convert_to_numpy=True,show_progress_bar=False)
    for mat,count in [(matrix,len(inputs)),(query,len(TESTS))]:
        if mat.shape!=(count,384) or not np.isfinite(mat).all() or not np.allclose(
                np.linalg.norm(mat,axis=1),1,atol=.005):
            raise ValueError('Vecteurs inattendus ou mal normalisés.')
    scores=query @ matrix.T
    tests=[]
    for (lang,q,target),values in zip(TESTS,scores):
        order=np.argsort(-values,kind='stable')
        rank=next((n for n,i in enumerate(order,1)
                   if any(r['id']==target for r in good[i]['refs'])),None) if target else None
        hits=[dict(**good[i],score=round(float(values[i]),5)) for i in order[:5]]
        tests.append(dict(language=lang,question=q,target=target,rank=rank,top=hits))
    return tests,long,limit,len(good)


def display(summary,tests):
    out=['''<!doctype html><html lang="fr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Recherche documentaire · Zakat</title>
<style>body{font:16px/1.5 system-ui;color:#18343c;background:#f5f8f7;max-width:1020px;margin:auto;padding:1.4rem}
h1{font-size:1.6rem}h2{font-size:1.12rem}section{background:white;border:1px solid #d4e3dc;border-radius:12px;padding:1rem;margin:1rem 0}
summary{cursor:pointer;font-weight:600}details{padding:.7rem 0;border-top:1px solid #d4e3dc}article{padding:.6rem;background:#f3f7f5}
[lang=ar]{font:22px/1.85 Arial}small{color:#6d4932;overflow-wrap:anywhere}b{color:#006858}</style>
<h1>Test de recherche multilingue</h1><section>''','<br>'.join(map(escape,summary)),'''</section>
<p>Le rang mesure la position d’un passage connu. Une autre source peut aussi être pertinente.
Le score de similarité ne mesure pas la fiabilité de la réponse.</p>''']
    for k,t in enumerate(tests,1):
        out.append(f'<section><b>Q{k} · {t["language"]}</b><h2 dir="auto">{escape(t["question"])}</h2>')
        if t['target']:
            out.append(f'<p>Témoin {escape(t["target"])} · rang {t["rank"]}</p>')
        else:
            out.append('<p>Contrôle hors sujet. La recherche classera des textes même en l’absence de réponse. Le futur chatbot devra refuser de répondre.</p>')
        for i,hit in enumerate(t['top'],1):
            label=' · témoin' if any(r['id']==t['target'] for r in hit['refs']) else ''
            titles=' · '.join(f"{r['source']} p. {', '.join(map(str,r['pages']))}" for r in hit['refs'])
            lang='ar' if hit['refs'][0]['source'].endswith('_ar.pdf') else 'en'
            out.append(f'<details {"open" if i==1 or label else ""}><summary>{i}. {escape(titles)} · {hit["score"]:.4f}{label}</summary><article dir="auto" lang="{lang}">{escape(hit["text"])}</article></details>')
        out.append('</section>')
    return ''.join(out)+'</html>'


def main(full):
    rows,digest=load_data()
    pool,apart=prepare(rows)
    items=sample(pool,full)
    path=ROOT/('recherche_complete' if full else 'recherche_pilote')
    print(f"Corpus vérifié. Textes uniques sélectionnés : {len(items)}",flush=True)
    os.environ['HF_HUB_OFFLINE']='1'
    os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
    os.environ['TOKENIZERS_PARALLELISM']='false'
    from sentence_transformers import SentenceTransformer
    model=SentenceTransformer(MODEL,local_files_only=True,trust_remote_code=False)
    tests,long,limit,n=evaluate(items,model)
    ranks=[t['rank'] for t in tests if t['target']]
    summary=[('Test élargi' if full else 'Test pilote équilibré, 20 textes maximum par livre'),
             f"Passages de départ : {len(rows)} | Mis à part : {len(apart)}",
             f"Répétitions regroupées : {len(rows)-len(apart)-len(pool)} | Textes uniques disponibles : {len(pool)}",
             f"Textes comparés : {n} | Dimensions : 384 | Références hors limite de {limit} tokens : {len(long)}"]
    for k,t in enumerate(tests,1):
        first=t['top'][0]
        info=f"rang {t['rank']}" if t['target'] else 'hors sujet, sans note'
        summary.append(f"Q{k} {t['language']} — {info} | premier : {first['refs'][0]['id']} ({first['score']:.4f})")
    summary.extend([f"Témoins dans les 5 premiers : {sum(r<=5 for r in ranks)}/{len(ranks)}",
                    "Aucune réponse générée. ChromaDB inchangée."])
    payload=dict(model=MODEL,corpus_sha256=digest,full=full,summary=summary,
                 excluded=apart,too_long=long,results=tests)
    write(path/'resultats.json',json.dumps(payload,ensure_ascii=False,indent=2))
    write(path/'bilan.txt','\n'.join(summary))
    write(path/'controle.html',display(summary,tests))
    print('\n'+'\n'.join(summary))
    print('Rapport :',path/'controle.html')
    if sys.platform=='win32':
        try:
            webbrowser.open((path/'controle.html').as_uri())
        except Exception:
            pass


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--complet',action='store_true')
    try:
        main(parser.parse_args().complet)
    except (OSError,ValueError,KeyError,ImportError,RuntimeError,TypeError,IndexError) as exc:
        sys.exit(f"Test interrompu — {exc}. Ignore les rapports précédents.")
