"use strict";
const $ = id => document.getElementById(id);
const personas = {
  sports_fan: ["Sports fan", "sports", 3],
  entertainment_fan: ["Entertainment fan", "entertainment", 4],
  current_affairs_fan: ["Current affairs fan", "politics, business and tech", 6],
};
const state = {mode:"watch", puzzle:null, replays:[], step:0, timer:null, current:null, loading:0};
const games = new Map();
const game = () => games.get(state.puzzle.id);
const replay = () => state.replays.find(r => r.persona === $("persona").value);
const events = () => state.mode === "play" ? game().events : replay().attempts.slice(0,state.step);
const selected = () => state.puzzle.slots.find(w => w.id === state.current);

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function fail(err) {
  $("error").textContent = err.message;
  $("error").hidden = false;
}
async function api(path, options) {
  const res = await fetch(path, options);
  const data = await res.json();
  if (!res.ok) throw Error(data.error || "Request failed. Please retry.");
  return data;
}
function positions(w) {
  return Array.from({length:w.length}, (_,i) => (w.row-1)*9+w.col-1+i*(w.direction==="across"?1:9));
}
function pick(id) {
  state.current = id;
  if (state.mode === "play") {
    game().current = id;
    $("guess").value = "";
  }
  draw();
  if (state.mode === "play" && !$("guess").disabled) $("guess").focus();
}
function stop() {
  clearInterval(state.timer);
  state.timer = null;
}
async function loadEdition() {
  stop();
  const token = ++state.loading;
  const id = $("edition").value;
  const [puzzle, replays] = await Promise.all([api("/api/puzzle/"+id), api("/api/replay/"+id)]);
  if (token !== state.loading) return;
  state.puzzle = puzzle;
  $("fixture").textContent = id.startsWith("upload-") ? "UPLOADED NEWS" : state.editionLabel;
  state.replays = replays;
  state.step = 0;
  if (!games.has(id)) games.set(id, {events:[], current:puzzle.slots[0].id, pending:false});
  state.current = state.mode === "play" ? game().current : replay().attempts[0]?.word;
  $("guess").value = "";
  draw();
}
function board(solved, history) {
  const occupied = new Map(), numbers = new Map(), letters = new Map();
  for (const w of state.puzzle.slots) {
    const cells = positions(w);
    numbers.set(cells[0], w.id.slice(0,-1));
    const answer = solved.get(w.id);
    cells.forEach((p,i) => {
      if (!occupied.has(p)) occupied.set(p,[]);
      occupied.get(p).push(w.id);
      if (answer) letters.set(p, answer[i]);
    });
  }
  const focusCells = new Set(selected() ? positions(selected()) : []);
  const nodes = Array.from({length:81}, (_,p) => {
    if (!occupied.has(p)) return el("span",undefined,"cell block");
    const ids = occupied.get(p);
    const cell = el("button",letters.get(p)||"", "cell");
    cell.classList.toggle("current",focusCells.has(p));
    cell.classList.toggle("solved",letters.has(p));
    cell.setAttribute("aria-label", "Row "+(1+Math.floor(p/9))+", column "+(1+p%9)+", "+ids.join(" and ")+", "+(letters.get(p)||"empty"));
    if (numbers.has(p)) cell.prepend(el("small",numbers.get(p)));
    cell.onclick = () => pick(ids[(ids.indexOf(state.current)+1)%ids.length]);
    return cell;
  });
  $("grid").replaceChildren(...nodes);
  let status = solved.size+" / 8 words solved";
  if (state.mode === "watch" && history.length === replay().attempts.length) {
    status += replay().gave_up ? " · Player gave up" : " · Replay complete";
  } else if (solved.size === 8) status += " · Puzzle complete!";
  $("boardStatus").textContent = status;
  $("meter").style.width = (solved.size/8*100)+"%";
}
function draw() {
  if (!state.puzzle) return;
  const human = state.mode === "play", history = events();
  const solved = new Map(history.filter(a=>a.correct).map(a=>[a.word,a.guess]));
  for (const [id,enabled] of [["watch",!human],["play",human]]) {
    $(id).classList.toggle("selected",enabled);
    $(id).setAttribute("aria-pressed",String(enabled));
  }
  $("watchPanel").hidden = human;
  $("playPanel").hidden = !human;
  $("panelTag").textContent = human ? "YOUR TURN" : "AGENT REPLAY";
  $("panelTitle").textContent = human ? "Solve an entry" : "Replay controls";
  board(solved,history);
  const [name, beat, limit] = personas[$("persona").value];
  $("rules").textContent = "Reads full articles on "+beat+" and headlines elsewhere. Stops after "+limit+" consecutive misses.";
  const finished = state.step >= replay().attempts.length;
  $("runReplay").textContent = state.timer ? "Ⅱ Pause" : finished ? "↻ Replay again" : state.step ? "▶ Resume" : "▶ Start replay";
  $("step").disabled = finished;
  $("count").textContent = history.length+" attempt"+(history.length===1?"":"s");
  const rows = history.slice().reverse().map(a=>{
    const row = el("div",undefined,"event"+(a.correct?"":" miss"));
    row.append(el("span",a.word,"feed-id"),el("strong",a.guess||"No guess"),el("em",a.correct?"✓ Solved":"× Miss"));
    return row;
  });
  $("feed").replaceChildren(...(rows.length ? rows : [el("p",human?"Select a clue and enter your answer.":"Start the replay to watch the "+name.toLowerCase()+" solve.","empty")]));
  if (human) {
    const w = selected(), done = solved.has(w.id);
    $("guess").setCustomValidity("");
    $("clueLabel").textContent = w.id+" · "+w.direction+" · "+w.length+" letters";
    $("clueText").textContent = w.clue;
    $("guess").maxLength = w.length;
    $("guess").disabled = done || game().pending;
    $("submitGuess").disabled = done || game().pending;
    $("guess").placeholder = done ? solved.get(w.id) : "Enter "+w.length+" letters";
  }
  $("clues").replaceChildren(...["across","down"].map(direction=>{
    const section = el("div");
    section.append(el("h3", direction==="across"?"Across":"Down"));
    for (const w of state.puzzle.slots.filter(w=>w.direction===direction)) {
      const btn = el("button",undefined,"clueline");
      btn.classList.toggle("chosen",w.id===state.current);
      btn.classList.toggle("done",solved.has(w.id));
      btn.append(el("span",w.id,"clue-id"),el("span",w.clue+" ("+w.length+")"));
      btn.onclick = () => pick(w.id);
      section.append(btn);
    }
    return section;
  }));
}
function advance() {
  const attempt = replay().attempts[state.step];
  if (attempt) {
    state.step++;
    state.current = attempt.word;
  }
  if (state.step === replay().attempts.length) stop();
  draw();
}
function startTimer() {
  state.timer = setInterval(advance,Number($("speed").value));
}
$("runReplay").onclick = () => {
  if (!state.puzzle) return;
  if (state.timer) stop();
  else {
    if (state.step >= replay().attempts.length) state.step=0;
    startTimer();
    advance();
  }
  draw();
};
$("step").onclick = () => {if (state.puzzle) {stop(); advance();}};
$("speed").onchange = () => {if (state.timer) {stop(); startTimer();}};
$("persona").onchange = () => {
  if (!state.puzzle) return;
  stop(); state.step=0; state.current=replay().attempts[0]?.word; draw();
};
for (const mode of ["watch","play"]) $(mode).onclick=()=>{
  if (!state.puzzle) return;
  stop(); state.mode=mode;
  state.current=mode==="play"? game().current : replay().attempts[Math.max(0,state.step-1)]?.word;
  $("guess").value=""; draw();
};
$("playPanel").onsubmit = async event => {
  event.preventDefault();
  if (state.mode!=="play" || !state.puzzle || game().pending) return;
  const id=state.puzzle.id, local=game(), w=selected(), guess=$("guess").value.trim().toUpperCase();
  if (guess.length!==w.length) {
    $("guess").setCustomValidity("This entry has "+w.length+" letters.");
    $("guess").reportValidity(); return;
  }
  local.pending=true; draw();
  try {
    const result=await api("/api/check/"+id,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({word:w.id,guess})});
    local.events.push({word:w.id,guess,correct:result.correct});
    if (state.puzzle.id===id && state.mode==="play" && state.current===w.id) {
      $("guess").value="";
      const solved=new Set(local.events.filter(a=>a.correct).map(a=>a.word));
      const next=state.puzzle.slots.find(slot=>!solved.has(slot.id));
      if (result.correct && next) state.current=local.current=next.id;
    }
  } catch(err) {fail(err);}
  finally {local.pending=false; draw(); if(state.mode==="play" && state.puzzle.id===id) $("guess").focus();}
};
$("guess").oninput=()=>$("guess").setCustomValidity("");
$("edition").onchange=()=>loadEdition().catch(fail);
function table(headers,rows) {
  const t=el("table"), head=el("tr");
  headers.forEach(h=>head.append(el("th",h))); t.append(head);
  for (const row of rows) {
    const tr=el("tr"); row.forEach(cell=>tr.append(el("td",cell))); t.append(tr);
  }
  return t;
}
async function learning() {
  const {rounds,evaluation}=await api("/api/learning");
  const training=el("article",undefined,"paper");
  training.append(el("h2","Five training rounds"),el("p","Target: 5 or 6 words per persona. Expand a round to see how its attempts changed the creator’s solve estimates."));
  for (const r of rounds) {
    const detail=el("details");
    detail.append(el("summary","Round "+r.round+" · "+r.date+" — "+Object.entries(r.scores).map(([p,n])=>personas[p][0]+" "+n).join(" / ")));
    detail.append(table(["Reading condition","Before","After","Hits / misses"],Object.keys(r.before).map(k=>[k,Math.round(100*r.before[k])+"%",Math.round(100*r.after[k])+"%",r.observed_success_failure[k].join(" / ")])));
    training.append(detail);
  }
  const held=el("article",undefined,"paper");
  held.append(el("h2","Held-out evaluation"),el("p","Scores out of eight on the same three editions, before and after training."),
    table(["Edition","Persona","Initial","Trained"],evaluation.days.flatMap(d=>Object.keys(personas).map(p=>[d.date,personas[p][0],d.baseline[p],d.trained[p]]))));
  const files=el("article",undefined,"paper");
  files.append(el("h2","Run artifacts"),el("p","The puzzle JSON files include answers and all three playthroughs."));
  for (const [name,label] of [["final-1.json","Puzzle 1"],["final-2.json","Puzzle 2"],["final-3.json","Puzzle 3"],["improvement_log.json","Improvement log"],["report.md","One-page report"]]) {
    const a=el("a",label); a.href="/files/"+name; files.append(a,document.createTextNode("　"));
  }
  $("analysis").replaceChildren(training,held,files);
}
function tab(log) {
  stop(); draw(); $("desk").hidden=log; $("learning").hidden=!log;
  $("logTab").classList.toggle("active",log); $("deskTab").classList.toggle("active",!log);
  if (log) learning().catch(fail);
}
$("deskTab").onclick=()=>tab(false); $("logTab").onclick=()=>tab(true);
async function init() {
  const listing=await api("/api/editions");
  state.editionLabel=listing.mode==="synthetic"?"MOCK NEWS EDITIONS":"NEWS EDITIONS";
  for (const e of listing.editions) {
    const date=new Date(e.date+"T12:00:00Z");
    $("edition").add(new Option(date.toLocaleDateString("en-US",{month:"long",day:"numeric",year:"numeric",timeZone:"UTC"}),e.id));
  }
  await loadEdition();
}
init().catch(fail);

const uploadDialog = $("uploadDialog");
$("openUpload").onclick = () => {
  stop();
  draw();
  if (!$("newsDate").value) {
    const now = new Date();
    now.setMinutes(now.getMinutes()-now.getTimezoneOffset());
    $("newsDate").value = now.toISOString().slice(0,10);
  }
  uploadDialog.showModal();
};
$("closeUpload").onclick = () => uploadDialog.close();
$("newsFile").onchange = async () => {
  const file = $("newsFile").files[0];
  if (!file) return;
  try {
    if (file.size > 80000) throw Error("Choose a text file with up to 20,000 characters.");
    const text = await file.text();
    if (text.length > 20000) throw Error("The file exceeds 20,000 characters.");
    $("newsText").value = text;
    $("uploadMessage").textContent = "";
  } catch (err) {
    $("uploadMessage").textContent = err.message;
  } finally {
    $("newsFile").value = "";
  }
};
$("uploadForm").onsubmit = async event => {
  event.preventDefault();
  if ($("generatePuzzle").disabled) return;
  $("generatePuzzle").disabled = true;
  $("uploadMessage").textContent = "Building the grid and running all three players…";
  try {
    const data = await api("/api/upload", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({text:$("newsText").value, date:$("newsDate").value, topic:$("newsTopic").value})
    });
    const count = Array.from($("edition").options).filter(o=>o.value.startsWith("upload-")).length+1;
    $("edition").add(new Option("Upload "+count+" · "+data.date, data.id));
    $("edition").value = data.id;
    await loadEdition();
    $("uploadMessage").textContent = "";
    uploadDialog.close();
  } catch (err) {
    $("uploadMessage").textContent = err.message;
  } finally {
    $("generatePuzzle").disabled = false;
  }
};
