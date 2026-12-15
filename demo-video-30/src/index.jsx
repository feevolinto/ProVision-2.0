import React from 'react';
import {AbsoluteFill, Composition,registerRoot,useCurrentFrame,spring} from 'remotion';
import {coast,points,links,cards} from './assets.json';
const names=['Nigel A. Angel','Yuji B. Azuhata','Feevol S. Into','Joshua Yacob E. Papica','Tyshaun Louis L. Siga','Jed Zephan N. Somera'];
const ids=['Graph','Heap','Union','Chain','Credits'];
const ease=f=>spring({frame:f,fps:60,config:{damping:23,stiffness:165}});
function Chart({f}){
 return <svg viewBox="0 0 800 730" style={{position:'absolute',left:905,width:910,top:125,transform:'scale('+(1+f/12000)+')'}}>
 <path d={coast} stroke="#7ca18b" strokeWidth="1.6" fill="#284e3e"/>
 {links.map(([a,b],i)=><line key={i} x1={points[a][0]} y1={points[a][1]} x2={points[b][0]} y2={points[b][1]} stroke="#b7dfc0" strokeWidth={2} pathLength={1} strokeDasharray="1" strokeDashoffset={1-ease(f-12-i*2)}/>)}
 {points.map(([x,y],i)=><circle key={i} cx={x} cy={y} r={7*ease(f-2*i)} fill={i<3?'#ffa766':'#e2f4da'} stroke="#163328" strokeWidth={2}/>)}</svg>
}
function Card({i}){
 const f=useCurrentFrame(),end=i===4,c=cards[i];
 const enter=d=>({opacity:ease(f-d),transform:'translateY('+(1-ease(f-d))*25+'px)'});
 return <AbsoluteFill style={{background:'#14352b',color:'#f4f6f1',fontFamily:'IBM Plex Sans, sans-serif',padding:'105px 132px'}}>
 <div style={{fontSize:26,letterSpacing:5,color:'#aed7bc',fontWeight:600}}>CMSC 122　 /　 {end?'FINAL PROJECT':'PROVISION 2.0'}</div>
 <div style={{position:'absolute',top:120,left:36,width:65,height:4,background:'#f0aa74'}}/>
 {end?<><Chart f={f}/><div style={{...enter(0),fontSize:100,letterSpacing:-4,fontWeight:600,marginTop:60}}>ProVision <span style={{color:'#ffb47b'}}>2.0</span></div>
 <div style={{fontSize:38,lineHeight:1.24}}>Mindanao Construction Supply<br/>Network Mapping System</div>
 <div style={{color:'#aed7bc',margin:'60px 0 15px',fontSize:25,letterSpacing:4}}>DEVELOPERS</div>
 {names.map((name,j)=><div key={j} style={{...enter(j*4+8),fontSize:40,lineHeight:1.45}}>{name}</div>)}</>:
 <><div style={{...enter(0),fontSize:78,fontWeight:600,marginTop:35,letterSpacing:-2}}>{c.title}</div>
 <div style={{fontSize:38,color:'#c3e5c9',marginBottom:42}}>{c.info}</div>
 <div style={{...enter(3),borderRadius:24,padding:'26px 40px',background:'#0e261f',fontFamily:'Maple Mono, monospace'}}>
 <div style={{color:'#f8b483',fontSize:26,marginBottom:20}}>src/{c.file}.py</div>
 {c.lines.map(([n,line],j)=><div key={n} style={{...enter(5+j*3),fontSize:36,lineHeight:1.76,whiteSpace:'pre'}}><span style={{color:'#84ab99'}}>{n}   </span>{line.split(/\b(for|in|if|while|return|is|not|None|append|push|union)\b/).map((p,k)=><span key={k} style={{color:k%2?'#ffb980':undefined}}>{p}</span>)}</div>)}</div></>}
 </AbsoluteFill>
}
function Root(){return ids.map((id,i)=><Composition key={id} id={id} component={Card} defaultProps={{i}} width={1920} height={i===4?1080:960} fps={60} durationInFrames={i===4?540:240}/>)}
registerRoot(Root);
