#set document(title: "Speech in the Gaps", author: "Lucas Schiavini", description: "Ten local speech recognizers and the anatomy of a five-second pause")
#let ink = luma(0)
#let ornament(c, z: 18pt) = text(font: "Hoefler Text Ornaments", size:z,c)
#let small(s, size:9.5pt) = text(font:"Baskerville",size:size,tracking:1.25pt,upper(s))
#let roman(i)=numbering("I",i)
#let folio() = context counter(page).get().first()
#set page(width:432pt,height:576pt,margin:(x:35pt,top:49pt,bottom:46pt),fill:white,
 header:context {let i=counter(page).get().first()
 if i>1 {set par(leading:4pt); small("Speech in the Gaps") ; h(1fr);small(if (i>=14 and i<=18) or (i>=24 and i<=28) {"Language atlas"} else if i>=19 {"Follow-up"} else {"Discovery"});line(length:100%,stroke:.65pt)}},
 footer:context {let i=counter(page).get().first()
 if i>1 {align(center)[#ornament("0",z:14pt) #h(6pt) #text(size:12pt,str(i)) #h(6pt) #ornament("0",z:14pt)]}})
#set text(font:"Baskerville",size:14.3pt,fill:ink,lang:"en",number-type:"lining",ligatures:true)
#set par(leading:.55em,spacing:.75em,justify:false)
#let rule(w:.6pt)=line(length:100%,stroke:w+ink)
#let section(title,tag)={
 pagebreak()
 block(above:0pt,below:7pt,small(tag))
 block(above:0pt,below:15pt,text(font:"Big Caslon",size:29pt,title))
}
#let note(body)=block(above:8pt,below:9pt)[#set text(size:12.2pt,style:"italic")
#set par(leading:.40em)
#body]
#let sub(t)=block(above:16pt,below:8pt,text(size:16pt,weight:"bold",t))
#let mark()={v(1fr);align(center,ornament("R",z:22pt))}
#let data(name)=csv("../evidence/"+name+".csv",row-type:dictionary)
#let names=("tiny":"TinyASR","parakeet":"Parakeet 110M","moonshine":"Moonshine Base","k110":"Kirinki 110M v2","global":"Kirinki Global","v3":"Parakeet v3","small":"Whisper Small","distil":"Distil Large v3","turbo":"Whisper Turbo","large":"Whisper Large v3")
#let name(x)=names.at(x.model)
#let num(s,d:2)={
 if s=="" {return [—]}
 let k=calc.round(float(s)*calc.pow(10,d))
 let div=calc.pow(10,d)
 if d==0{return str(k)}
 str(calc.quo(k,div))+"."+("0"*d+str(calc.rem(k,div))).slice(-d)
}
#let gridtable(head,body,sz:12pt,pad:3.1pt,widths:auto)={
 set text(size:sz,number-width:"tabular")
 set par(leading:.2em)
 block(above:9pt,below:9pt)[
 #table(columns:if widths==auto{(1fr,)+((auto,)*(head.len()-1))}else{widths},
 align:(x,y)=>if x==0{left+horizon}else{right+horizon},
 inset:(x:4pt,y:pad+1.35pt),stroke:none,
 table.hline(stroke:1pt),..head.map(a=>text(weight:"bold",a)),table.hline(stroke:.55pt),
 ..body.flatten(),table.hline(stroke:.8pt))]
}
#let repo="https://github.com/lschiavini/speech-in-the-gaps"
#let endline(s)={v(1fr);rule();note(s)}
#let display(t)=block(above:9pt,below:14pt)[#set par(leading:.40em)
#text(size:23pt,style:"italic",t)]
#align(center)[
#set par(leading:.2em,spacing:.4em)
#rule(w:1.6pt)
#v(-4pt)
#rule()
#v(4pt)
#small("A study of local speech recognition",size:9pt)
#v(11pt)
#text(font:"Big Caslon",size:45pt)[Speech in the Gaps]
#v(7pt)
#text(size:17pt,style:"italic")[Ten machines and a five-second pause]
#v(3pt)
#image("sun.svg",width:288pt)
#v(3pt)
#small("Lucas Schiavini",size:12pt)
#v(7pt)
#text(size:13pt,style:"italic")[Revised reader’s edition  ·  December 2026]
#v(1fr)
#rule()
#v(-4pt)
#rule(w:1.6pt)
]
#section("The argument","An invitation to listen")
#display[The speaker paused. A transcript kept going for another 141 words.]
We counted words twice on each replay. Before our filter, 28 of 30 replays had words. After it, only one did.

The first part follows a single piece of sound through ten local transcription systems. The second asks how much of the result survives a change of speaker or language.

#v(3pt)
#for (t,n) in (("The pause and its afterlife",3),("What a seed controls",5),("The cost of a speech gate",7),("Thirty readings of one address",8),("Other speakers, other errors",10),("Size, speed and memory",11),("Seventy-five language panels",13),("A new sample and paired results",19),("The expanded language atlas",24),("Sound controls and timing",29),("A reader’s verdict",31),("Sources and reproduction",32)){
 block(above:6pt,below:6pt)[#link((page:n,x:0pt,y:0pt))[#text(size:14pt,t) #h(1fr) #text(size:14pt,str(n))]]
}
#endline[The ornament on the cover traces the sound of the pause around its inner ring. Taller strokes mark louder moments.]
#section("What happened at 5:32","I   /   The recording")
At Stanford in 2005, Steve Jobs finished the first of three stories. He paused before beginning the second. The microphone picked up a few small sounds. There is no intelligible speech in the gap.

#image("pause.svg",width:100%)
#v(-6pt)
#text(size:11pt)[5:32.46 #h(1fr) 5.18 seconds #h(1fr) 5:37.64]
#note[The strokes show the peak amplitude on a logarithmic scale in each slice of the recording. The quiet interval still has structure.]

The first experiment produced a strange result. Our pipeline retained 179 normalized words from Whisper Turbo. A second run retained none. No one had logged which random choices the decoder made.

This study returns to those same 82,880 audio samples. It records every attempt, changes one condition at a time where possible, and checks whether a failure can be repeated.
#mark()
#section("Seed seventeen","II   /   Reproduction")
#display[Our filter erased the words in 27 of the 30 replays.]
Thirty fresh processes received the same recording. Each started with a different random seed, numbered 0 to 29. The library returned scoring words 28 times. Two outputs had none after normalization. Our extra filter kept words in a single replay.

#sub[Counting what survived]
Seed 17 repeated a phrase until the transcript held 141 words. Our scoring software expanded “I’m” to “I am” sixteen times. That explains the published count of 157.

A fresh checkout reproduced the result. So did a full pass through the address. The text from the pause matched the isolated clip exactly.

#gridtable(("Turbo on the full speech","Edits","Word error"),(("Other 29 runs","24","1.04%"),("Seed 17","181","7.85%")),sz:13pt,pad:5pt)
#endline[The added filter drops segments with a no-speech probability above 0.6 or an average log probability below −1. Seed 12 lost all 100 of its normalized words.]
#section("A hundred identical answers","III   /   Sampling")
It looked reassuring. In one running copy of Turbo, the filter kept no words in 100 calls. Even the decoder’s intermediate numbers were identical.

#sub[A smaller experiment]
Give the sampler 64 equally likely choices. Ask for 16 draws. Change the seed and try again. In the installed MLX Whisper build, the compiled function returned the same sequence for four different seeds.

The uncompiled function gave four sequences. Explicitly tracking random state in the compiler gave the same four. The first seed reproduced its own sequence.

#gridtable(("Turbo condition","Calls","With words","Longest"),(("One warm process","100","0","0"),("Fresh processes","30","1","157"),("Uncompiled sampler","100","2","29")),sz:12pt,pad:4pt)
#note[Counts follow the project filter. The last column counts normalized words in the longest retained burst.]
Four systems filled the gap on every warm replay. Kirinki 110M gave three words, Whisper Small nine, Distil four and Large v3 two. Six retained no words. Repetition within one process tells us little about a new process.
#mark()
#section("Where the cut falls","IV   /   The seam")
The software split the recording into chunks. The quiet interval became a chunk of its own. It gave Turbo a difficult little assignment. There was room noise and no surrounding sentence to explain it.

At seed 17, the stock decoder tried six temperatures. On the last attempt, the same four-word sequence occurred 16 times. The pipeline accepted the result.

#gridtable(("Change at seed 17","Observed result"),(("Pause alone","157 words"),("Greedy decoding","Empty"),("Uncompiled sampling","Empty"),("External speech gate","Skipped"),("Two seconds on either side","Speech resumes")),sz:12.6pt,pad:4pt)
#note[With two seconds of context, the text goes directly from the end of the first story to the start of the next.]
Some invented timestamps reached 6:00.88, over 23 seconds beyond the clip. Removing words by timestamp alone left part of the error behind. The gate analysis removed the complete block in decoder order.
#mark()
#section("The price of quiet","V   /   A counterexample")
A voice activity detector asks whether a stretch of sound contains speech. If the answer is no, the recognizer can skip it. This worked beautifully on the Stanford pause.

Then the detector met a quiet, 3.6-second recording from Common Voice. It rejected that too. This time someone was talking.

#display[Ten real words disappeared.]
Large v3 had produced 128 words for that clip, with 127 edits against the reference. An empty transcript cost ten deletions. Removing the whole clip made the overall English score look much better.

#gridtable(("72 English clips","Before gate","After gate"),(("Whisper Large v3","13.71%","5.04%"),("Whisper Turbo","6.08%","6.15%"),("TinyASR","8.01%","8.01%")),sz:12.5pt,pad:4pt)
#endline[This simulation replaces a rejected clip with empty text. It keeps the missing reference words in the denominator.]
#section("Thirty readings of one address","VI   /   The Stanford results")
Each substitution, insertion or deletion costs one edit. Divide by 2,305 words in the published reference to get the word error rate. Lower is better.
#gridtable(("System","Median %","Worst %","Revised %"),data("summary").map(x=>(name(x),x.median,x.maximum,x.delivery)),sz:12.4pt,pad:4pt)
#note[The first two columns describe 30 full runs per system. The last gives the median against a revised reference with 14 changes after listening to the recording.]
The revised text brought every score down. One AI listener could see the predictions, so the size of that drop depends on editorial judgment.
#endline[The scoring window runs from 0:23 to 14:45. It excludes the announcements and opening thanks.]
#section("The words worth keeping","VII   /   Names and numbers")
If a transcript becomes a set of notes, a missing name can make a whole passage hard to use. How many of the same names and numbers survived transcription?
#gridtable(("System","Names of 39","Numbers of 35"),data("summary").map(x=>(name(x),num(x.names,d:0),num(x.numbers,d:0))),sz:12.6pt,pad:4.2pt)
Parakeet v3 kept every number and lost three name tokens. Whisper Small matched its count for names despite making more edits overall.
#endline[Median counts across runs. These are selected reference positions on one minimum-edit alignment. Extra names or numbers invented elsewhere carry no penalty in this table.]
#section("Other speakers, other errors","VIII   /   A second sample")
The English set has 1,349 words across 72 recordings. The Brazilian Portuguese set has 314 words across 12. We pool word edits within each set.
#let corpus=data("corpus")
#gridtable(("System","English %","95% interval","Brazil %"),corpus.filter(x=>x.dataset=="English").map(x=>{
 let pt=corpus.find(y=>y.model==x.model and y.dataset=="pt_br")
 (name(x),x.wer,x.low+"–"+x.high,if pt==none{"—"}else{pt.wer})
}),sz:12pt,pad:4pt)
Parakeet v3 made 57 edits in English. Large v3 made ten in Portuguese. Small samples make close finishes hard to call.
#endline[The English intervals resample clips. Speakers can recur. A dash means we did not run that model in Portuguese. The language atlas shares 24 clips with this sample.]
#section("Eight seconds, thirty times","IX   /   A Mac with an M3 Max")
Each system transcribed the same eight seconds after an initial call. Speed is audio duration divided by median elapsed time. A speed of 10× means the call took eight tenths of a second.
#gridtable(("System","Weights","Peak RSS","Time, ms","Speed"),data("profile").map(x=>(name(x),x.mib,x.peak_mib,num(float(x.warm_s)*1000,d:1),num(x.rtfx,d:1)+"×")),sz:11.8pt,pad:4pt)
#note[Weights and peak resident memory are in MiB. The memory figure misses some accelerator allocations. Kirinki 110M includes unused editing weights.]
TinyASR starts a child process and loads weights each time. The others keep a model in memory. These speeds describe the software we ran on a 64 GiB Mac. Power use remains unknown.
#mark()
#section("The cost of the first call","X   /   Two kinds of waiting")
A voice memo might open a recognizer once. A captioning app might keep it open all afternoon. The same model can feel quite different in those two settings.

#small("Seconds for eight seconds of speech")
#note[The thin line shows initialization plus the first call. The solid bar shows a typical later call. Both start at zero.]
#for x in data("profile").sorted(key:x=>float(x.cold_s)){
 block(above:8pt,below:8pt)[#grid(columns:(102pt,1fr,38pt,38pt),align:(left,horizon,right,right),text(size:12pt,name(x)),stack(dir:ttb,spacing:2pt,rect(width:float(x.cold_s)*58pt,height:1pt,fill:black,stroke:none),rect(width:float(x.warm_s)*58pt,height:5pt,fill:black,stroke:none)),text(size:12pt,num(x.cold_s)),text(size:12pt,num(x.warm_s)))]
}
#rule()
#note[The numbers give first and later calls, in that order. The clock excludes Python startup, downloads and reading the audio.]
Kirinki 110M v2 finished first in both trials. The first call took 149 milliseconds. A typical later one took 49.
#mark()
#section("How far does English travel?","XI   /   The multilingual test")
TinyASR lists 94 settings in 38 packs. We ran each setting on twelve clips. We scored 75 language panels and used 19 further settings to check that script and dialect options ran.

#sub[Where the same recordings were available]
#gridtable(("Against TinyASR","Tiny lower","Tied","Rival lower"),(("Kirinki Global","3","1","8"),("Parakeet v3","12","0","12"),("Whisper Small","66","0","4"),("Whisper Turbo","51","1","19"),("Whisper Large v3","47","1","23")),sz:12.3pt,pad:4pt)
Each row counts panels with a lower character error rate. Global tied TinyASR in English. It did worse in Italian, Mandarin and Vietnamese. Each comparison uses the panels shared by that pair.

#note[For English the four additional systems scored 5.81% for Parakeet 110M, 5.33% for Moonshine Base, 5.17% for Kirinki 110M and 3.18% for Distil Large v3.]
#endline[The atlas uses 900 clips in archive order. The 12 English and 12 Portuguese clips also appear in the earlier speech sample. Together the sets contain 960 distinct recordings.]
#let notes=(
 [The test includes 68 panels from FLEURS, six from Common Voice 17 and one from SinhalaASR-test. Different sources can change the difficulty of the task.],
 [We count character edits after case folding and Unicode normalization. Spaces and punctuation drop out. This makes spacing mistakes invisible.],
 [Insertions can lift an error rate above 100%. A long stretch of invented text can dominate a twelve-clip panel.],
 [We count Unicode code points. A vowel mark can count as a separate edit. The cost of an error varies by writing system.],
 [The archive contains clip-level counts and intervals. Script and dialect checks reuse recordings and give no independent evidence of dialect accuracy.])
#for i in range(5){
 let rows=data("languages").slice(i*15,i*15+15)
 section(rows.first().language+" to "+rows.last().language,"Discovery error, %    /    "+roman(i+1)+" of V")
 text(size:12.4pt)[Read across each row. Lower is better. A dash means untested.]
 gridtable(("Language","Tiny","K.G.","P.3","Sm.","Turbo","L.3"),rows.map(x=>(x.language,num(x.tiny,d:1),num(x.global,d:1),num(x.v3,d:1),num(x.small,d:1),num(x.turbo,d:1),num(x.large,d:1))),sz:12.1pt,pad:4.2pt)
 note[TinyASR · Kirinki Global · Parakeet v3 · Whisper Small, Turbo and Large v3. Each row pools twelve recordings. These are character errors.]
 endline(notes.at(i))
}
#section("A second set of ears","XII   /   The follow-up")
#display[How much of the result would survive a change of recording?]
The original word and character tables shared 24 recordings. Recounting one sentence in smaller units can be revealing, but it gives the speaker no chance to say something new.

This time we excluded the original audio and sentences. We fixed the selection rule before hearing any new prediction. Each language contributed a pool of 24 clips, rising to 72 for English, Italian and Brazilian Portuguese.

#sub[Two halves of the same draw]
We put the candidates in a reproducible shuffled order. The first half tests the original pattern. The second half is a reserve. The expanded analysis uses both halves. Its answer depends in part on the first.

Two English sources added 37 clips, one per speaker within each source. In all, the new study has 1,981 speech recordings and 30 sound controls.
#endline[These are early files from the same archives. More recordings help, but they need not represent new speakers or unfamiliar training material.]
#section("Which results held up?","XIII   /   Counting panels")
Each row compares the same two systems on shared language panels. Count a panel for TinyASR when it needs fewer character edits than its rival.
#let report=data("replication-summary")
#let rivalnames=("global","v3","small","turbo","large")
#let result(q,k)=report.find(x=>x.rival==q and x.scope==k)
#gridtable(("Other system","Panels","First half","Reserve","Both"),rivalnames.map(q=>(names.at(q),result(q,"primary").panels,result(q,"primary").tiny_lower,result(q,"reserve").tiny_lower,result(q,"expanded").tiny_lower)),sz:12pt,pad:4pt)
#note[The three right columns count panels where TinyASR had lower error. A tie counts for neither system. The last column pools edits across clips before comparing the pair.]
#sub[A change of direction]
#let versus=result("large","expanded")
On the original recordings TinyASR needed fewer edits than Large v3 in 47 panels. On the expanded sample that count was #versus.tiny_lower. In #versus.reversed panels the two systems traded places outright.

Of the 252 pairs, 199 favored the same system in both halves. The order reversed for 52 pairs. One pair tied on the first half.
#endline[Shared translations create connections between panels. The counts describe these particular samples. They are a poor basis for a global ranking.]
#section("New voices","XIV   /   Word error rates")
#let speech=data("new-speech")
#let group(q,m,k)=speech.find(x=>x.panel==q and x.model==m and x.arm==k)
#let err(q,m,k)=if group(q,m,k)==none{[—]}else{num(group(q,m,k).wer)}
English now includes 72 FLEURS clips, 24 from Common Voice and 13 from TED. Portuguese has 72 clips. The English columns show the same calls on either side of our confidence filter.
#gridtable(("System","Before %","After %","Brazil, after %"),data("summary").map(x=>(name(x),err("English",x.model,"returned"),err("English",x.model,"kept"),err("pt",x.model,"kept"))),sz:11.9pt,pad:4pt)
#note[The added filter applies only to Whisper and Distil. We still count every dropped reference word. A dash marks an untested language.]
Turbo made one fewer edit than Large v3 in English and two fewer in Portuguese. Both paired 95% intervals include zero.
#endline[FLEURS supplied 72% of the English words. Giving each source equal weight put Parakeet v3 first at 7.45%, ahead of Large v3 at 7.67% and Turbo at 7.71%.]
#section("Two alphabets, one voice","XV   /   Serbian")
The original Serbian table shows 90.9% for Whisper Large v3. That number looked like a failure to recognize the speaker. Many words had simply arrived in the Latin alphabet while the reference used Cyrillic.

#sub[Convert both strings to Latin script]
#let serb=data("replication").filter(x=>x.panel=="sr" and x.scope=="expanded" and x.arm=="kept")
#let discovery=data("discovery-scripts")
#gridtable(("Serbian","Old %","Latin %","New %","Latin %"),serb.map(x=>{
let a=discovery.find(y=>y.model==x.model and y.panel=="sr")
(name(x),num(a.raw),num(a.latin),num(x.cer),num(x.latin_cer))}),sz:12pt,pad:4pt)
#note[Each pair of columns starts with the original spelling. The second column in each pair measures character error after the same conversion on both sides.]
If an application requires Cyrillic text, the original penalty matters. A reader comfortable with either alphabet might care more about the second score.
#endline[This conversion can erase distinctions. It is a sensitivity check. No native speaker independently adjudicated the readings.]
#section("How much can twelve tell us?","XVI   /   Paired comparisons")
Count the difference in character edits on each recording. Swap the two systems’ labels independently for each clip. How often would this give a gap at least as large in either direction?

#display[Twelve clips allow only 4,096 ways to swap the labels.]
Even a unanimous result has two equally extreme arrangements. For 233 of 252 tests the primary sample was too small to pass Holm’s correction at the 5% level.

#sub[Two differences passed]
Large v3 made 41 fewer errors than TinyASR in the first 36 Italian clips. On the reserve it made one more. Turbo made 83 fewer errors than TinyASR in Brazilian Portuguese and 42 fewer on the reserve.

Neither reserve difference passed the same correction. Pooling both halves kept the Portuguese result below the threshold. The pooled analysis is exploratory.
#endline[Each swap assumes exchangeable labels under the null. The 24 Bashkir clips, for example, came from only two speakers. Treating each clip as independent exaggerates certainty.]
#let rep=data("replication").filter(x=>x.scope=="expanded" and x.arm=="kept")
#let value(q,n)={
let r=rep.find(x=>x.panel==q and x.model==n)
if r==none{[—]}else{num(r.cer,d:1)}}
#for i in range(5){
 let rows=data("languages").slice(i*15,i*15+15)
 section(rows.first().language+" to "+rows.last().language,"Expanded character error, %    /    "+roman(i+1)+" of V")
 text(size:12.4pt)[Read across each row. Lower is better. A dash means untested.]
 gridtable(("Language","Tiny","K.G.","P.3","Sm.","Turbo","L.3"),rows.map(x=>(x.language,value(x.panel,"tiny"),value(x.panel,"global"),value(x.panel,"v3"),value(x.panel,"small"),value(x.panel,"turbo"),value(x.panel,"large"))),sz:12.1pt,pad:4.2pt)
 note[TinyASR · Kirinki Global · Parakeet v3 · Whisper Small, Turbo and Large v3. The Whisper columns include the project filter.]
 endline[Each row uses 24 new clips, or 72 for English, Italian and Portuguese. Character errors include script differences and can exceed 100% through insertions.]
}
#section("A breath in the room","XVII   /   New sound controls")
We selected ten recordings each of typing, applause and breathing from distinct sources. A positive means the English normalizer found at least one word. The labels do not rule out voices in the background.
#let sounds=data("new-sounds").filter(x=>x.group=="all")
#gridtable(("System","Before","Kept","Longest kept"),sounds.filter(x=>x.arm=="kept").map(x=>(name(x),sounds.find(y=>y.model==x.model and y.arm=="returned").positive,x.positive,x.max_words)),sz:12.4pt,pad:4pt)
#note[The first two counts give positive clips out of 30. The last gives words in the longest retained output. Turbo went from 242 words in total to 23. The same filter erased two English speech transcripts.]
The external speech detector rejected all the typing and applause, and nine breaths out of ten. It accepted all 1,981 new speech clips. The earlier quiet recording on page 7 still cautions against treating it as infallible.
#mark()
#section("A fairer clock","XVIII   /   Repeated calls")
This time each pipeline received twelve English clips of different lengths, three times each after initialization. Speed divides total audio time by total elapsed time. A larger multiple means faster transcription.
#let profile=data("latency-summary")
#gridtable(("System","Median ms","95th %ile","Speed"),profile.map(x=>(if x.model=="resident"{"TinyASR resident"}else{name(x)},num(x.median_ms,d:1),num(x.p95_ms,d:1),num(x.rtfx,d:1)+"×")),sz:12pt,pad:3.8pt)
#note[The median and 95th percentile summarize 36 warm calls. The first call is excluded from both and recorded separately.]
A second TinyASR worker kept its weights in memory and opened a fresh session per file. All 37 outputs, including the first, matched the original worker.
#endline[These are software timings on one Mac. Different decoders and memory lifetimes affect how much work each call does.]

#section("A reader’s verdict","XIX   /   Choosing a recognizer")
#display[One edit separated two systems across 2,084 English words.]
Parakeet v3 made the fewest errors on the original English tests. On the new recordings Turbo edged Large v3 by one word. On the new Common Voice clips alone Parakeet v3 led again.

#sub[Start with the intended use]
For English dictation, compare those three on a few minutes from your own microphone. Include a quiet passage. For a multilingual application, check whether the writing system matches what the reader expects.

#sub[Measure the whole application]
Keeping TinyASR in memory more than doubled its speed here. Filtering changed which words reached the page. The same recognizer can behave differently inside two applications.

#sub[Keep the recording]
Check an unfamiliar name, a number or a suspiciously fluent passage against the sound. Listen at the cuts, especially where the transcript seems to have nothing to say.
#mark()
#section("How to hear it again","XX   /   Sources and colophon")
#link(repo)[#text(size:14pt,weight:"bold")[github.com/lschiavini/speech-in-the-gaps]]

Clone the repository on Apple Silicon. With uv and FFmpeg installed, run each line in its own process from the project directory.

#block(inset:(y:6pt),stroke:(top:.7pt,bottom:.7pt),width:100%)[
#set text(size:12pt)
```
uv run --frozen quick.py 17
uv run --frozen quick.py 18
```
]
#sub[What to check]
After filtering, the first replay kept 157 normalized words and the next kept zero. Compare the saved digests. Changes to the software or machine may change either answer.
#sub[What to read]
#link("https://archive.org/details/SteveJobsStanfordCollegeSpeech")[The Stanford recording] and the #link("https://book.stevejobsarchive.com/#sid-1136")[Steve Jobs Archive] supply the opening test. The #link(repo+"/blob/main/FINDINGS.md")[results] and #link(repo+"/blob/main/METHODOLOGY.md")[methods] give the data behind each comparison. The #link(repo+"/blob/main/REPRODUCIBILITY.md")[reproduction notes] record the independent AI code review and its findings.

This exploratory study began with a known failure. The review covered code and results. An independent human transcription would strengthen the evidence.
#endline[Set in Baskerville and Big Caslon, with Hoefler ornaments. The cover and waveform were drawn from the recorded pause.]
