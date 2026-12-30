#set document(title: "Speech in the Gaps", author: "Lucas Schiavini", description: "Ten local speech recognizers and the anatomy of a five-second pause")
#let ink = luma(0)
#let ornament(c, z: 18pt) = text(font: "Hoefler Text Ornaments", size:z,c)
#let small(s, size:9.5pt) = text(font:"Baskerville",size:size,tracking:1.25pt,upper(s))
#let roman(i)=numbering("I",i)
#let folio() = context counter(page).get().first()
#set page(width:432pt,height:576pt,margin:(x:35pt,top:49pt,bottom:46pt),fill:white,
 header:context {let i=counter(page).get().first()
 if i>1 {set par(leading:4pt); small("Speech in the Gaps") ; h(1fr);small(if i>=14 and i<=18 {"Language atlas"} else {"A field study"});line(length:100%,stroke:.65pt)}},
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
#text(size:13pt,style:"italic")[Reader’s edition  ·  December 2026]
#v(1fr)
#rule()
#v(-4pt)
#rule(w:1.6pt)
]
#section("The argument","An invitation to listen")
#display[The speaker stopped. One transcript kept going for another 157 words.]
Three things changed the result. The recognizer mattered. So did where the recording was cut, and whether the software started afresh.

The first part follows a single piece of sound through ten local transcription systems. The second asks how much of the result survives a change of speaker or language.

#v(3pt)
#for (t,n) in (("The pause and its afterlife",3),("What a seed controls",5),("The cost of a speech gate",7),("Thirty readings of one address",8),("Other speakers, other errors",10),("Size, speed and memory",11),("Seventy-five language panels",13),("A reader’s verdict",19),("Sources and reproduction",20)){
 block(above:8pt,below:8pt)[#link((page:n,x:0pt,y:0pt))[#text(size:14pt,t) #h(1fr) #text(size:14pt,str(n))]]
}
#endline[The ornament on the cover traces the sound of the pause around its inner ring. Taller strokes mark louder moments.]
#section("What happened at 5:32","I   /   The recording")
At Stanford in 2005, Steve Jobs finished the first of three stories. He paused before beginning the second. The microphone picked up a few small sounds. There is no intelligible speech in the gap.

#image("pause.svg",width:100%)
#v(-6pt)
#text(size:11pt)[5:32.46 #h(1fr) 5.18 seconds #h(1fr) 5:37.64]
#note[The strokes show the peak amplitude on a logarithmic scale in each slice of the recording. The quiet interval still has structure.]

The first experiment produced a strange result. Whisper Turbo filled the gap with 179 words. A second run skipped the gap. No one had logged which random choices the decoder made.

This study returns to those same 82,880 audio samples. It records every attempt, changes one condition at a time where possible, and checks whether a failure can be repeated.
#mark()
#section("Seed seventeen","II   /   Reproduction")
#display[Twenty-nine transcripts were empty. The other one had 157 words.]
Turbo received exactly the same audio in 30 fresh Python processes. Each process began with a different random seed, numbered 0 through 29. Only the one assigned seed 17 produced words.

#sub[Checking an unlikely result]
The same seed produced the same text on a second attempt. A clean checkout of the public code produced it again. The three outputs had identical digital fingerprints.

The error also survived a full reading of the address. Concatenating the 16 segments Turbo assigned to the gap gave the same fingerprint as the isolated clip.

#gridtable(("Turbo on the full speech","Edits","Word error"),(("Other 29 runs","24","1.04%"),("Seed 17","181","7.85%")),sz:13pt,pad:5pt)
#endline[The earlier 179 words and the later 157 words are separate observations. Only the second has a verified replay.]
#section("A hundred identical answers","III   /   Sampling")
It looked reassuring. In one running copy of Turbo, the clip came back empty 100 times. Even the decoder’s intermediate numbers were identical.

#sub[A smaller experiment]
Give the sampler 64 equally likely choices. Ask for 16 draws. Change the seed and try again. In the installed MLX Whisper build, the compiled function returned the same sequence for four different seeds.

The uncompiled function returned four different sequences. Repeating the first seed brought back the first sequence.

#gridtable(("Turbo condition","Calls","With words","Longest"),(("One warm process","100","0","0"),("Fresh processes","30","1","157"),("Uncompiled sampler","100","2","29")),sz:12pt,pad:4pt)
#note[The last column counts normalized words in the longest burst. The uncompiled sampler changes the implementation.]
Four other systems filled the gap on every warm replay. Kirinki 110M gave three words, Whisper Small nine, Distil four and Large v3 two. The remaining six stayed quiet. Repetition within one process tells us little about a new process.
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
#endline[The English intervals resample clips. Speakers can recur. A dash means we did not run that model in Portuguese. The language atlas uses a separate selection and metric.]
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
#endline[The atlas uses 900 clips in archive order. Some may also appear in the earlier sample. Never add the two sample sizes.]
#let notes=(
 [The test includes 68 panels from FLEURS, six from Common Voice 17 and one from SinhalaASR-test. Different sources can change the difficulty of the task.],
 [We count character edits after case folding and Unicode normalization. Spaces and punctuation drop out. This makes spacing mistakes invisible.],
 [Insertions can lift an error rate above 100%. A long stretch of invented text can dominate a twelve-clip panel.],
 [We count Unicode code points. A vowel mark can count as a separate edit. The cost of an error varies by writing system.],
 [The archive contains clip-level counts and intervals. Script and dialect checks reuse recordings and give no independent evidence of dialect accuracy.])
#for i in range(5){
 let rows=data("languages").slice(i*15,i*15+15)
 section(rows.first().language+" to "+rows.last().language,"Character error, %    /    "+roman(i+1)+" of V")
 text(size:12.4pt)[Read across each row. Lower is better. A dash means untested.]
 gridtable(("Language","Tiny","K.G.","P.3","Sm.","Turbo","L.3"),rows.map(x=>(x.language,num(x.tiny,d:1),num(x.global,d:1),num(x.v3,d:1),num(x.small,d:1),num(x.turbo,d:1),num(x.large,d:1))),sz:12.1pt,pad:4.2pt)
 note[TinyASR · Kirinki Global · Parakeet v3 · Whisper Small, Turbo and Large v3. Each row pools twelve recordings.]
 endline(notes.at(i))
}
#section("A reader’s verdict","XII   /   Choosing a recognizer")
#display[For an English transcript, I would start with Parakeet v3.]
It had the lowest word error on both English tests. It also left all twelve non-speech probes blank in the default control run. A speaker with a different accent or microphone deserves a fresh test.

#sub[When storage matters]
TinyASR’s English weights and speech detector occupied 38.6 MiB. That figure covers one pack. Keeping every language on disk would change the calculation.

#sub[When the language changes]
For Brazilian Portuguese, Large v3 made three fewer edits than Kirinki Global or Turbo. I would try all three on the intended recording before choosing.

#sub[When a mistake matters]
Keep the audio. Check a surprising name, a number or a suspiciously fluent passage against it. Listen at the cuts, especially where the transcript seems to have nothing to say.
#mark()
#section("How to hear it again","XIII   /   Sources and colophon")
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
The first replay gave 157 words and the next gave zero. Compare the saved digests. Changes to the software or machine may change either answer.
#sub[What to read]
#link("https://archive.org/details/SteveJobsStanfordCollegeSpeech")[The Stanford recording] and the #link("https://book.stevejobsarchive.com/#sid-1136")[Steve Jobs Archive] supply the opening test. The repository’s #link(repo+"/blob/main/METHODOLOGY.md")[methods] trace each corpus and model. Its #link(repo+"/blob/main/REPRODUCIBILITY.md")[reproduction notes] record the independent AI code review and its findings.

This exploratory study began with a known failure. The review covered code and partial results. Independent human transcription and a new sample would strengthen the evidence.
#endline[Set in Baskerville and Big Caslon, with Hoefler ornaments. The cover and waveform were drawn from the recorded pause.]
