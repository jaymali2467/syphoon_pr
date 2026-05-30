require('dotenv').config();
const express  = require('express');
const { spawn } = require('child_process');
const fs        = require('fs');
const path      = require('path');
const cors      = require('cors');

const app  = express();
const PORT = process.env.PORT || 3000;
const DATA_FILE     = path.join(__dirname, 'scraped_data.json');
const SCHEDULE_FILE = path.join(__dirname, 'schedule.json');

app.use(cors());
app.use(express.json());
app.use(express.static(__dirname));

app.get('/', (req, res) => { res.redirect('/dashboard.html'); });

const jobs = {};
let jobCounter = 0;
function newJobId() { return `job_${++jobCounter}_${Date.now()}`; }

let pool = null;
try {
  const { Pool } = require('pg');
  if (process.env.DATABASE_URL) {
    pool = new Pool({ connectionString: process.env.DATABASE_URL, ssl: { rejectUnauthorized: false } });
    pool.query(`
      CREATE TABLE IF NOT EXISTS products (asin TEXT PRIMARY KEY, data JSONB NOT NULL, updated_at TIMESTAMPTZ DEFAULT NOW());
      CREATE TABLE IF NOT EXISTS scrape_log (id SERIAL PRIMARY KEY, asin TEXT, status TEXT, comp_mode TEXT, category TEXT, subcategory TEXT, started_at TIMESTAMPTZ, finished_at TIMESTAMPTZ);
    `).then(() => console.log('  ✅ Neon DB connected')).catch(e => console.warn('  ⚠ Neon DB init:', e.message));
  } else {
    console.log('  ℹ  DATABASE_URL not set — file-only mode');
  }
} catch(e) { console.log('  ℹ  pg not installed — run: npm install pg'); }

async function dbSave(product) {
  if (!pool) return;
  try { await pool.query(`INSERT INTO products (asin,data,updated_at) VALUES ($1,$2,NOW()) ON CONFLICT (asin) DO UPDATE SET data=EXCLUDED.data,updated_at=NOW()`, [product.asin, JSON.stringify(product)]); } catch(e) { console.warn('  ⚠ DB save:', e.message); }
}
async function dbDelete(asin) {
  if (!pool) return;
  try { await pool.query('DELETE FROM products WHERE asin=$1', [asin]); } catch(e) {}
}
async function dbLoadAll() {
  if (!pool) return null;
  try { const {rows} = await pool.query('SELECT data FROM products ORDER BY updated_at DESC'); return rows.map(r=>r.data); } catch(e) { return null; }
}
async function dbLog(j) {
  if (!pool) return;
  try { await pool.query(`INSERT INTO scrape_log (asin,status,comp_mode,category,subcategory,started_at,finished_at) VALUES ($1,$2,$3,$4,$5,$6,$7)`, [j.asin,j.status,j.comp_mode,j.category||null,j.subcategory||null,j.startedAt,j.finishedAt||new Date().toISOString()]); } catch(e) {}
}

let scheduleTimer = null;
let schedulerStatus = { running:false, intervalMins:0, nextRunAt:null, lastRunAt:null, currentlyRunning:false };

function loadScheduleConfig() { try { if(fs.existsSync(SCHEDULE_FILE)) return JSON.parse(fs.readFileSync(SCHEDULE_FILE,'utf8')); } catch(e){} return {enabled:false,intervalMins:15}; }
function saveScheduleConfig(cfg) { fs.writeFileSync(SCHEDULE_FILE,JSON.stringify(cfg,null,2)); }

async function runScheduledScrape() {
  if (schedulerStatus.currentlyRunning) return;
  if (!fs.existsSync(DATA_FILE)) return;
  let data; try { data = JSON.parse(fs.readFileSync(DATA_FILE,'utf8')); } catch(e) { return; }
  const products = data.products||[];
  if (!products.length) return;
  schedulerStatus.currentlyRunning = true;
  schedulerStatus.lastRunAt = new Date().toISOString();
  for (const p of products) {
    await new Promise((resolve) => {
      const jobId = newJobId();
      jobs[jobId] = { status:'running', asin:p.asin, comp_mode:p.comp_mode||'brand', category:p.category, subcategory:p.subcategory, log:[], startedAt:new Date().toISOString(), finishedAt:null, error:null, scheduled:true };
      const args = ['scraper.py',p.asin,String(p.my_price||p.price||0),String(p.cost||0),String(p.floor||0),String(p.map||0),'--comp-mode',p.comp_mode||'brand','--category',p.category||'auto','--subcategory',p.subcategory||'','--custom-search',''];
      const proc = spawn('python', args, {cwd:__dirname});
      proc.stdout.on('data', chunk => chunk.toString().split('\n').filter(Boolean).forEach(l=>jobs[jobId].log.push(l)));
      proc.stderr.on('data', chunk => chunk.toString().split('\n').filter(Boolean).forEach(l=>jobs[jobId].log.push('ERR: '+l)));
      proc.on('close', async code => {
        jobs[jobId].finishedAt = new Date().toISOString();
        jobs[jobId].status = code===0?'done':'failed';
        if(code!==0) jobs[jobId].error=`Exit code ${code}`;
        if(code===0 && fs.existsSync(DATA_FILE)) { try { const f=JSON.parse(fs.readFileSync(DATA_FILE,'utf8')); const pr=(f.products||[]).find(x=>x.asin===p.asin); if(pr) await dbSave(pr); } catch(_){} }
        await dbLog(jobs[jobId]);
        resolve();
      });
    });
  }
  schedulerStatus.currentlyRunning = false;
  schedulerStatus.lastRunAt = new Date().toISOString();
}

function startScheduler(mins) {
  stopScheduler();
  if (!mins||mins<1) return;
  const ms = mins*60*1000;
  schedulerStatus = {...schedulerStatus, running:true, intervalMins:mins, nextRunAt:new Date(Date.now()+ms).toISOString()};
  scheduleTimer = setInterval(async()=>{ schedulerStatus.nextRunAt=new Date(Date.now()+ms).toISOString(); await runScheduledScrape(); }, ms);
  console.log(`  [Scheduler] Started — every ${mins} min(s).`);
}
function stopScheduler() {
  if(scheduleTimer){clearInterval(scheduleTimer);scheduleTimer=null;}
  schedulerStatus = {...schedulerStatus, running:false, nextRunAt:null, intervalMins:0};
}

const savedConfig = loadScheduleConfig();
if (savedConfig.enabled && savedConfig.intervalMins>0) startScheduler(savedConfig.intervalMins);

app.get('/api/data', async (req, res) => {
  const dbProds = await dbLoadAll();
  if (dbProds && dbProds.length>0) {
    const success = dbProds.filter(p=>p.scrape_status==='ok').length;
    return res.json({ products:dbProds, total:dbProds.length, success, success_rate:Math.round(success/dbProds.length*100), scraped_at:new Date().toISOString(), source:'neon' });
  }
  if (!fs.existsSync(DATA_FILE)) return res.json({products:[],total:0,success:0,success_rate:0,scraped_at:null,source:'empty'});
  try { const d=JSON.parse(fs.readFileSync(DATA_FILE,'utf8')); d.source='file'; res.json(d); } catch(e) { res.status(500).json({error:'Failed to read data'}); }
});

app.post('/api/scrape', (req, res) => {
  const { asin, my_price=0, cost=0, floor=0, map=0, comp_mode='brand', category='auto', subcategory='', custom_search='', zipcode='', marketplace='com' } = req.body;
  if (!asin||asin.length!==10) return res.status(400).json({error:'Invalid ASIN'});
  const jobId = newJobId();
  jobs[jobId] = { status:'running', asin:asin.toUpperCase(), comp_mode, category, subcategory, zipcode, marketplace, log:[], startedAt:new Date().toISOString(), finishedAt:null, error:null };
  res.json({ jobId, status:'running' });
  const args = ['scraper.py',asin.toUpperCase(),String(my_price),String(cost),String(floor),String(map),'--comp-mode',comp_mode,'--category',category,'--subcategory',subcategory||'','--custom-search',custom_search||'','--zipcode',zipcode||'','--marketplace',marketplace||'com'];
  const proc = spawn('python', args, {cwd:__dirname});
  proc.stdout.on('data', chunk=>chunk.toString().split('\n').filter(Boolean).forEach(l=>jobs[jobId].log.push(l)));
  proc.stderr.on('data', chunk=>chunk.toString().split('\n').filter(Boolean).forEach(l=>jobs[jobId].log.push('ERR: '+l)));
  proc.on('close', async code => {
    jobs[jobId].finishedAt = new Date().toISOString();
    jobs[jobId].status = code===0?'done':'failed';
    if(code!==0) jobs[jobId].error=`Process exited with code ${code}`;
    if(code===0 && fs.existsSync(DATA_FILE)) { try { const d=JSON.parse(fs.readFileSync(DATA_FILE,'utf8')); const pr=(d.products||[]).find(x=>x.asin===asin.toUpperCase()); if(pr) await dbSave(pr); } catch(_){} }
    await dbLog(jobs[jobId]);
  });
});

app.get('/api/jobs/:id', (req, res) => { const j=jobs[req.params.id]; if(!j) return res.status(404).json({error:'Not found'}); res.json(j); });
app.get('/api/jobs', (req, res) => { res.json(Object.entries(jobs).map(([id,j])=>({jobId:id,asin:j.asin,status:j.status,comp_mode:j.comp_mode,category:j.category,startedAt:j.startedAt,finishedAt:j.finishedAt,scheduled:j.scheduled||false})).sort((a,b)=>new Date(b.startedAt)-new Date(a.startedAt)).slice(0,50)); });
app.get('/api/scheduler', (req, res) => { res.json({...schedulerStatus, config:loadScheduleConfig()}); });
app.post('/api/scheduler', async (req, res) => {
  const {action, intervalMins} = req.body;
  if(action==='start'){ const m=parseInt(intervalMins)||15; saveScheduleConfig({enabled:true,intervalMins:m}); startScheduler(m); res.json({ok:true,status:schedulerStatus}); }
  else if(action==='stop'){ stopScheduler(); saveScheduleConfig({enabled:false,intervalMins:parseInt(intervalMins)||15}); res.json({ok:true,status:schedulerStatus}); }
  else if(action==='run_now'){ res.json({ok:true,message:'Triggered'}); await runScheduledScrape(); }
  else res.status(400).json({error:'Unknown action'});
});
app.get('/api/groq/status', (req, res) => {
  const configured = !!(process.env.GROQ_API_KEY && process.env.GROQ_API_KEY.length > 10);
  res.json({ configured, model: configured ? 'llama-3.1-8b-instant' : null });
});

app.get('/api/db/status', async (req, res) => {
  if(!pool) return res.json({connected:false,reason:'DATABASE_URL not set or pg not installed'});
  try { const {rows}=await pool.query('SELECT COUNT(*) as count FROM products'); res.json({connected:true,product_count:parseInt(rows[0].count)}); } catch(e) { res.json({connected:false,reason:e.message}); }
});
app.delete('/api/data/:asin', async (req, res) => {
  const asin = req.params.asin.toUpperCase();
  await dbDelete(asin);
  try { if(!fs.existsSync(DATA_FILE)) return res.json({ok:true}); const d=JSON.parse(fs.readFileSync(DATA_FILE,'utf8')); d.products=(d.products||[]).filter(p=>p.asin!==asin); d.total=d.products.length; d.success=d.products.filter(p=>p.scrape_status==='ok').length; d.success_rate=d.total?Math.round(d.success/d.total*100):0; fs.writeFileSync(DATA_FILE,JSON.stringify(d,null,2)); res.json({ok:true,remaining:d.products.length}); } catch(e){res.status(500).json({error:e.message});}
});
app.delete('/api/data', async (req, res) => {
  try { if(pool) await pool.query('DELETE FROM products'); if(fs.existsSync(DATA_FILE)) fs.unlinkSync(DATA_FILE); res.json({ok:true}); } catch(e){res.status(500).json({error:e.message});}
});

app.listen(PORT, '0.0.0.0', () => {
  console.log(`\n  ✅ PriceIQ server on port ${PORT}`);
  console.log(`  📄 Dashboard: http://localhost:${PORT}/dashboard.html\n`);
});