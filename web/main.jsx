import React, {useEffect, useRef, useState} from 'react'
import {createRoot} from 'react-dom/client'
import {ArrowUp, CalendarDays, Layers, MessageCircle, X} from 'lucide-react'
import './styles.css'

const money = (amount, currency='USD', compact=false) => Number(amount).toLocaleString('en-US', {
  style:'currency', currency, notation:compact?'compact':'standard',
  maximumFractionDigits:compact?1:2, minimumFractionDigits:compact?0:2
})
const day = iso => new Date(iso+'T12:00').toLocaleDateString('en-US',{month:'short',day:'numeric'})
async function request(url, options){
  const res = await fetch(url, options)
  if(!res.ok) {
    const body = await res.json().catch(()=>({}))
    throw Error(body.error || 'Request failed. Check the Python server and retry.')
  }
  return res.json()
}

function Chart({rows, week, select}) {
  const {subsidiary,currency,buffer}=rows[0]
  const values=rows.map(r=>Number(r.closing))
  const min=Math.min(...values,buffer), max=Math.max(...values,buffer)
  const x=i=>10+24*i, y=v=>145-128*(v-min)/(max-min||1)
  const points=values.map((v,i)=>x(i)+','+y(v)).join(' ')
  const current=rows[week-1]
  return <article>
    <div className="row"><h3>{subsidiary}</h3><small>{currency}</small></div>
    <strong>{money(current.closing,currency)}</strong>
    <div className={current.shortfall>0?'red':'green'}>
      {current.shortfall>0 ? money(current.shortfall,currency)+' short' :
        Number(current.closing)===Number(buffer)?'At buffer':money(current.closing-buffer,currency)+' above buffer'}
    </div>
    <svg viewBox="0 0 308 185" role="img" aria-label={subsidiary+' Friday cash by week. Select a week with the slider for exact amounts.'}>
      {[17,81,145].map(v=><path key={v} stroke="#edf0f3" d={'M0 '+v+'h308'}/>)}
      <path d={'M0 '+y(buffer)+'h308'} stroke="#ae702c" strokeDasharray="5 4" strokeWidth="1.5"/>
      <polyline points={points} fill="none" stroke="#354fc3" strokeWidth="2.5" strokeLinejoin="round"/>
      <path d={'M'+x(week-1)+' 7v147'} stroke="#8292aa" strokeDasharray="2 3"/>
      {values.map((v,i)=><g key={i}>
        <circle cx={x(i)} cy={y(v)} r={week===i+1?6:4} stroke="white" strokeWidth="1.5"
          fill={rows[i].shortfall>0?'#d64638':'#354fc3'}/>
        {i%3===0 && <text x={x(i)} y="177" textAnchor="middle" fontSize="11" fill="#53617a">W{i+1}</text>}
        <rect x={x(i)-12} width="24" height="185" fill="transparent" onClick={()=>select(i+1)} style={{cursor:'pointer'}}>
          <title>{day(rows[i].friday)} · {money(v,currency)}</title>
        </rect>
      </g>)}
    </svg>
    <div className="row muted">Minimum buffer <b>{money(buffer,currency,true)}</b></div>
  </article>
}

function Ask({dialog,model}){
  const [q,setQ]=useState(''),[answer,setAnswer]=useState(''),[busy,setBusy]=useState(false)
  async function ask(question){
    if(busy || !question.trim()) return
    setQ(question); setBusy(true); setAnswer('')
    try{
      const result=await request('/api/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question})})
      setAnswer(result.answer || result.error)
    }catch(e){setAnswer(e.message)}finally{setBusy(false)}
  }
  return <dialog ref={dialog} aria-label="Ask Runway">
    <div className="row"><h2>Ask Runway</h2><button aria-label="Close" onClick={()=>dialog.current.close()}><X size={18}/></button></div>
    <p>Ask about the forecast or try a scenario. <br/>Mode: {model==='offline'?'Offline rules':model}</p>
    {["What happens if India's payroll moves a week earlier?",'Which subsidiary is closest to breaching in week 6?','How much does the plan cost in total?'].map(s=>
      <button className="question" disabled={busy} key={s} onClick={()=>ask(s)}>{s}</button>)}
    <form onSubmit={e=>{e.preventDefault();ask(q)}}>
      <input aria-label="Question" value={q} disabled={busy} placeholder="Ask a question" onChange={e=>setQ(e.target.value)}/>
      <button className="primary" disabled={!q.trim()||busy} aria-label="Send"><ArrowUp size={20}/></button>
    </form>
    <p role="status">{busy?'Calculating…':answer}</p>
  </dialog>
}

function Dashboard({forecast,plan,model}){
  const dialog=useRef(null)
  const [funded,setFunded]=useState(false)
  const [week,select]=useState(Math.min(...forecast.filter(r=>r.shortfall>0).map(r=>r.week),13))
  const subsidiaries=[...new Set(forecast.map(r=>r.subsidiary))]
  const rows=forecast.map(r=>{
    const p=plan.weekly.find(p=>p.subsidiary===r.subsidiary && p.week===r.week)
    return funded?{...r,closing:p.closing,shortfall:p.shortfall}:r
  })
  return <>
    <header><nav className="row"><div className="brand"><Layers color="#425bd0"/> Runway <span>Halden Group</span></div>
      <button className="primary" onClick={()=>dialog.current.showModal()}><MessageCircle size={17}/> Ask Runway</button></nav></header>
    <main>
      <div className="row wrap"><h1>Cash forecast</h1><div className="muted inline"><CalendarDays size={16}/> Jan 4 – Apr 2, 2027</div></div>
      <div className="row wrap controls">
        <div className="tabs">{['Before funding','After funding'].map((label,i)=>
          <button key={label} aria-pressed={funded===!!i} onClick={()=>setFunded(!!i)}>{label}</button>)}</div>
        <div className="inline legend"><i/>Friday cash <i/>Below buffer <i/>Buffer</div>
      </div>
      <label>Week {week} · {day(rows.find(r=>r.week===week).friday)}
        <input type="range" min="1" max="13" value={week} onChange={e=>select(Number(e.target.value))}/>
      </label>
      <section>{subsidiaries.map(name=><Chart key={name} rows={rows.filter(r=>r.subsidiary===name)} week={week} select={select}/>)}</section>
      <div className="row wrap plan"><h2>Funding plan</h2>
        <div className="inline wrap"><span>Cost <b>{money(plan.cost_usd)}</b></span>
        <span>Remaining shortfall <b className={plan.shortfall_usd>0?'red':''}>{money(plan.shortfall_usd)}</b></span></div>
      </div>
      <div className="table"><table>
        <thead><tr>{['Date','Subsidiary','Action','Asset or recipient','Arrival','Amount','Cost (USD)'].map(s=><th key={s}>{s}</th>)}</tr></thead>
        <tbody>{plan.actions.map((a,i)=><tr key={i}>
          <td>{day(a.date)}</td><td>{a.subsidiary}</td><td className="action">{a.action}</td>
          <td>{a.target||'—'}</td><td>{a.arrival_date?day(a.arrival_date):'—'}</td>
          <td>{money(a.amount,a.currency)}</td><td>{money(a.cost_usd)}</td>
        </tr>)}</tbody>
      </table>{!plan.actions.length && <p>No funding actions needed.</p>}</div>
    </main>
    <Ask dialog={dialog} model={model}/>
  </>
}

function App(){
  const [data,setData]=useState(null),[error,setError]=useState('')
  useEffect(()=>{request('/api/data').then(setData).catch(e=>setError(e.message))},[])
  return data?<Dashboard {...data}/>:<main role="status">{error||'Loading cash forecast…'}</main>
}
createRoot(document.getElementById('root')).render(<App/>)
