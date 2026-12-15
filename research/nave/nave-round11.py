import json,re,collections
from pathlib import Path
p=Path('/mnt/data'); data=json.loads((p/'nave-round10.json').read_text()); groups={
'核心信仰':'FAITH|GRACE OF GOD|SALVATION|REDEMPTION|REPENTANCE|FORGIVENESS|GOD|JESUS, THE CHRIST|HOLY SPIRIT|GOSPEL|RESURRECTION|JUSTIFICATION|RIGHTEOUSNESS|HOLINESS|SANCTIFICATION|ATONEMENT|REGENERATION|WORD OF GOD|ASSURANCE|OBEDIENCE|UNBELIEF|SIN',
'灵性生活':'PRAYER|PRAISE|THANKFULNESS|WORSHIP|MEDITATION|FASTING|INTERCESSION|GLORIFYING GOD|CONFESSION|WAITING|WATCHFULNESS|TEMPTATION|REVERENCE|SELF-DENIAL',
'人生处境':'AFFLICTIONS AND ADVERSITIES|BEREAVEMENT|DISEASE|DESPONDENCY|DOUBTING|OLD AGE|POOR|PERSECUTION|SUFFERING|TROUBLE|SORROW|MOURNING|CARE|ENEMY|OPPRESSION|LABOR|ORPHAN|WIDOW',
'品格与德行':'PATIENCE|HUMILITY|HONESTY|KINDNESS|MEEKNESS|FAITHFULNESS|COURAGE|DILIGENCE|CONTENTMENT|INTEGRITY|SINCERITY|WISDOM|MERCY|PERSEVERANCE|ANGER|ENVY|PRIDE|SELFISHNESS|PURITY|TRUTH|CHARITABLENESS|UNSELFISHNESS|TEMPERANCE|JUSTICE',
'家庭与人际':'LOVE|FAMILY|MARRIAGE|CHILDREN|PARENTS|MOTHER|HUSBAND|WIFE|FRIENDSHIP|NEIGHBOR|HOSPITALITY|BROTHER|FRIENDS|STRIFE|REVENGE',
'生命与盼望':'HOPE|PEACE|JOY|HAPPINESS|DEATH|LIFE|HEAVEN|IMMORTALITY|REST|BLESSING|GIFTS FROM GOD|LONGEVITY',
'教会与事奉':'CHURCH|FELLOWSHIP|BAPTISM|COMMUNION|MISSIONS|PREACHING|APOSTLES|OFFERINGS|TITHES|TESTIMONY|MINISTER, Christian|SERVANT|ELDER',
'神学专题':'TRINITY|PREDESTINATION|LAW|PROPHECY|DOCTRINES|COVENANT|KINGDOM OF HEAVEN|MIRACLES|REVELATION|JUDGMENT|HELL|SATAN|DEMONS|ANGEL (Holy Trinity)|ANGEL (a spirit)',
'圣经人物':'AARON|ABRAHAM|ADAM|MOSES|DAVID|SOLOMON|PAUL|PETER|JOHN|JAMES|MARY|JOSEPH|JOSHUA|DANIEL|JOB|ISAAC|JACOB|SAMUEL|ELIJAH|ELISHA|NOAH|ISAIAH|JEREMIAH|EZEKIEL|NEHEMIAH|ESTHER|RUTH'}
lookup={v:k for k,vs in groups.items() for v in vs.split('|')}; rows=[]
for t in data['topics']:
 name=t['topic']; ps=t['paragraphs']; n=sum(len(q['references']) for q in ps); links=sum(len(q['links']) for q in ps); sample=' '.join(q['text'] for q in ps[:3]); cat=lookup.get(name); method='curated_title'; reason='主题名称直接符合该分类，进入后续经文内容审核。'
 if name=='SIN' and re.search('wilderness|desert',sample,re.I) and n<20:cat='历史与地理';reason='同名地理条目，非罪的信仰主题。'
 if not n and links:cat='交叉索引';method='structure';reason='无独立经文引用，有交叉链接；保留原索引。'
 if not cat:
  method='heuristic';cat='待人工判定';reason='未命中明确主题或可靠性质规则，暂不进入产品。'
  for c,pat in [('圣经人物',r'\b(son|daughter|wife|father|mother|brother|sister) of\b|\b(a man|a priest|a prophet|a Levite|a king)\b'),('历史与地理',r'\b(city|town|village|territory|district|province|mountain|valley|river|tribe|country) (of|in|near|on|between)\b'),('自然与器物',r'\b(a species of|a kind of|a plant|a tree|a bird|a fish|a metal|a measure|a garment)\b')]:
   if re.search(pat,sample,re.I):cat=c;reason='开头段落命中性质线索；仅作初筛，须人工复核。';break
 grade='P1' if cat in list(groups)[:6] else 'P2' if cat in ['教会与事奉','圣经人物'] and method=='curated_title' else 'P3' if cat=='神学专题' else '研究库'
 rows.append(dict(topic_id=t['id'],original_english=name,category=cat,priority=grade,reason=reason,method=method,review_status='pending_content_review',reference_count=n,paragraph_count=len(ps),crosslink_count=links,source_excerpt=sample[:350]))
assert len(rows)==5322 and len({r['topic_id'] for r in rows})==5322
report={'total':len(rows),'categories':dict(collections.Counter(r['category'] for r in rows)),'priorities':dict(collections.Counter(r['priority'] for r in rows)),'methods':dict(collections.Counter(r['method'] for r in rows)),'status':'initial rule-based triage, not individual semantic review'}
(p/'nave-round11-review.json').write_text(json.dumps({'report':report,'topics':rows},ensure_ascii=False,indent=2));print(report)