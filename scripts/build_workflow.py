import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
nodes=[
 {"parameters":{"httpMethod":"POST","path":"repoguard","responseMode":"responseNode","options":{}},"name":"Review request","type":"n8n-nodes-base.webhook","typeVersion":2,"position":[0,0],"id":"7ecf9a48-b125-451c-847b-623390485cd8","webhookId":"92324b92-a5ab-42e0-a415-9c4bdb0cdda9"},
 {"parameters":{"jsCode":"const b = $input.first().json.body; if (!b || typeof b !== 'object' || Array.isArray(b)) return [{json:{mode:'invalid'}}]; if (Object.keys(b).some(k=>!['mode','repository'].includes(k))) return [{json:{mode:'invalid'}}]; if (b.mode === 'fixture' && !Object.hasOwn(b,'repository')) return [{json:{mode:'fixture'}}]; if (b.mode === 'public' && typeof b.repository==='string' && b.repository.length<=180) return [{json:{mode:'public',repository:b.repository}}]; return [{json:{mode:'invalid'}}];"},"name":"Validate intake","type":"n8n-nodes-base.code","typeVersion":2,"position":[260,0],"id":"9a11c4ed-82b8-42b3-9b3f-59798143a4d0"},
 {"parameters":{"method":"POST","url":"http://127.0.0.1:8765/audit","sendBody":True,"specifyBody":"json","jsonBody":"={{ JSON.stringify($json) }}","options":{"timeout":45000}},"name":"Scoped review worker","type":"n8n-nodes-base.httpRequest","typeVersion":4.2,"position":[520,0],"id":"b8a24ca7-bca4-4296-9eaa-223043b857d8"},
 {"parameters":{"jsCode":"const r = $input.first().json; const s=['draft_ready','needs_review','rejected','unavailable']; if (!s.includes(r.status)) return [{json:{status:'unavailable',reason:'Unexpected worker response'}}]; return [{json:r}];"},"name":"Verify result contract","type":"n8n-nodes-base.code","typeVersion":2,"position":[780,0],"id":"bbb185c8-cdb7-4a0c-bba4-097402e81010"},
 {"parameters":{"respondWith":"json","responseBody":"={{ $json }}","options":{"responseCode":"={{ $json.status === 'rejected' ? 422 : ($json.status === 'unavailable' ? 503 : 200) }}"}},"name":"Return draft report","type":"n8n-nodes-base.respondToWebhook","typeVersion":1.4,"position":[1040,0],"id":"6c943997-fc4f-4ba2-ac60-4ced8954429f"},
]
connections={a["name"]:{"main":[[{"node":b["name"],"type":"main","index":0}]]} for a,b in zip(nodes,nodes[1:])}
doc={"name":"RepoGuard AI - read-only review","nodes":nodes,"connections":connections,"active":False,"settings":{"executionOrder":"v1","saveDataSuccessExecution":"none","saveDataErrorExecution":"none","saveManualExecutions":False},"versionId":"8226aea0-f91e-4be6-8ee4-4b3c1dcc8d21","pinData":{}}
(ROOT/"workflow"/"repoguard.json").write_text(json.dumps(doc,indent=2)+"\n")
