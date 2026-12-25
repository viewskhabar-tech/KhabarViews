// Comedy section: "Fufa ji ko manao" game and tap-to-reveal scenes. Loaded on comedy pages only.
{
// Scenes marked data-reveal show their first two lines, then one more per tap. Without JS everything is visible.
document.querySelectorAll(".scene [data-reveal]").forEach(box=>{
  const items=[...box.children];let n=2;if(items.length<4)return;
  items.slice(n).forEach(e=>e.hidden=true);
  const mk=t=>{const b=document.createElement("button");b.type="button";b.className="cbtn";b.textContent=t;return b};
  const next=mk(box.dataset.reveal||"Phir kya hua?"),all=mk("Sab dikhao");
  const show=()=>{if(n<items.length)items[n++].hidden=false;if(n>=items.length){next.remove();all.remove()}};
  next.onclick=show;all.onclick=()=>{while(n<items.length)show()};
  box.after(next,all);
});
const g=document.querySelector(".game .gplay");
if(g){
g.hidden=false;const q=x=>g.querySelector(x);
const face=m=>{const t=m*14;q('.gface').innerHTML=`<path d="M30 200Q34 150 120 146Q206 150 210 200Z" fill="#17338f"/><path d="M98 148L120 176L142 148Z" fill="#fff"/><ellipse cx="120" cy="92" rx="58" ry="64" fill="${['#e8b088','#e8a07c','#e58a6b','#df735a','#d65a4a'][m]}" stroke="#1a1530" stroke-width="4"/><path d="M62 82Q58 40 84 34Q72 56 70 84ZM178 82Q182 40 156 34Q168 56 170 84Z" fill="#cfcfd6"/><g stroke="#1a1530" stroke-width="7" stroke-linecap="round"><path d="M76 ${74-t/4}L106 ${76+t/4}M164 ${74-t/4}L134 ${76+t/4}"/></g><circle cx="94" cy="92" r="6" fill="#1a1530"/><circle cx="146" cy="92" r="6" fill="#1a1530"/><g fill="none" stroke="#1a1530" stroke-width="4"><circle cx="94" cy="92" r="19"/><circle cx="146" cy="92" r="19"/><path d="M113 92h14"/></g><path d="M84 124Q104 104 120 118Q136 104 156 124Q136 128 120 122Q104 128 84 124Z" fill="#cfcfd6" stroke="#1a1530" stroke-width="3"/><path d="M102 ${138+m}Q120 ${134-m*3} 138 ${138+m}" fill="none" stroke="#1a1530" stroke-width="4" stroke-linecap="round"/>${m>2?'<path d="M44 40q-14 -10 -4 -26M196 40q14 -10 4 -26" fill="none" stroke="#e3226f" stroke-width="7" stroke-linecap="round"/>':''}`};
const R=[["Fufa ji pahunch gaye. Aap kya bolenge?",
["Aaiye Fufa ji, baithiye!","Baithiye? Matlab khade rehne layak bhi nahi samjha."],
["Arre, aap aa gaye!","“Aa gaye”? Matlab umeed nahi thi."],
["(Chup-chaap pair chhu lo)","Ek hi pair chhua. Doosre ne kya bigaada tha?"]],
["Khaane ka time.",
["Fufa ji, khaana lagwa dun?","Itni jaldi khila ke bhej rahe ho?"],
["Khaana bas thodi der mein.","Theek hai. Bhookha aaya tha, bhookha jaaunga. Yaad rakha jaayega."],
["(Plate khud bana ke do)","Paneer ke teen piece. Mama ji ki plate mein chaar hain. Main gin ke aaya hoon."]],
["Family photo!",
["Fufa ji, beech mein aaiye!","Beech mein? Taaki is baar crop na kar pao? Achha hai, seekh rahe ho."],
["Fufa ji, thoda side mein.","“Thoda side mein.” Meri poori zindagi teen shabdon mein."],
["Fufa ji, photo aap kheench do.","(Photo mein sirf unka angootha hai. Woh galti nahi thi.)"]],
["Fufa ji jaane lage. Aakhri mauka.",
["Ruk jaiye na, Fufa ji!","Ab bol rahe ho? Bag maine 4 baje pack kar liya tha. Aaya 5 baje tha."],
["Theek hai Fufa ji, phir milte hain!","Dekha? Ek baar bhi nahi roka."],
["(Kuch mat bolo)","Koi kuch nahi bola. Matlab meeting karke tay kiya hai."]]];
const pct=[62,79,91,99,140];let k=0;
const btn=(t,f)=>{const b=document.createElement("button");b.type="button";b.textContent=t;b.onclick=f;q(".gopt").append(b);return b};
const set=(lab,w)=>{q(".glab").textContent=lab;q(".gbar i").style.width=Math.min(100,w)+"%"};
function ask(){const r=R[k];q(".gsay").textContent=r[0];q(".gopt").textContent="";r.slice(1).forEach(o=>btn(o[0],()=>answer(o[1])))}
function answer(t){k++;face(k);set("Naraazgi: "+pct[k]+"%"+(k==4?". Meter ne resign kar diya.":""),pct[k]);q(".gsay").textContent=t;q(".gopt").textContent="";
  btn(k<4?"Aage badho":"Result dekho",k<4?ask:end).focus({preventScroll:true})}
function end(){q(".gsay").textContent="Badhai ho! Fufa ji naraaz ho gaye. Koi bhi jawab dete, yahi hota. Ghar jaake unhone Bua ji se kaha: “Shaadi achhi thi.”";q(".gopt").textContent="";
  btn("Dobara koshish karo. Shayad is baar.",()=>{k=0;face(0);set("Naraazgi: 62%. Pichhli baar wali bhi yaad hai.",62);ask()});
  const a=document.createElement("a");a.className="cwa";a.target="_blank";a.rel="noopener";
  a.href="https://wa.me/?text="+encodeURIComponent("Maine Fufa ji ko manane ki koshish ki. Naraazgi 140%. Ab tu try kar: "+location.href.split("#")[0]+"#fufa");
  a.textContent="Family group mein bhejo (Fufa ji ko chhod ke)";q(".gopt").append(a)}
face(0);set("Naraazgi: 62%. Aapne abhi kuch bola bhi nahi.",62);ask();
}
}
