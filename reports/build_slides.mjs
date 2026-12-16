/**
 * Build the local PowerPoint from the project's latest measured results.
 * Run from the repository root after notebook 17. No network access is needed.
 * Set RUNTIME_NODE_MODULES to the directory containing @oai/artifact-tool.
 * Optional: PRESENTATIONS_SKILL_DIR and RUNTIME_PYTHON enable package validation.
 */
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {execFileSync} from 'node:child_process';
import {createRequire} from 'node:module';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = process.cwd();
const modules = process.env.RUNTIME_NODE_MODULES || process.env.CODEX_PRIMARY_RUNTIME_NODE_MODULES;
const resolve = modules ? createRequire(path.join(modules, 'loader.cjs')).resolve : createRequire(import.meta.url).resolve;
const {Presentation, PresentationFile} = await import(pathToFileURL(resolve('@oai/artifact-tool')).href);
const [input, output] = process.argv.slice(2);
const python = process.env.FMCG_PYTHON || path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const data = JSON.parse(input && input !== '-' ? await fs.readFile(input, 'utf8') :
  execFileSync(python, ['-B', path.join(here, 'slide_data.py')], {
    cwd: root, encoding: 'utf8', env: {...process.env, PYTHONPATH: [root, path.join(root, 'src')].join(path.delimiter)}
  }));
const target = path.resolve(output || path.join(here, 'FMCG.pptx'));
const workspace = path.resolve(process.env.SLIDE_WORKSPACE || root);
const scratch = path.resolve(process.env.SLIDE_CHECK || path.join(root, 'artifacts', 'slide-check'));
const skillDir = process.env.PRESENTATIONS_SKILL_DIR;
const skill = skillDir ? await import(pathToFileURL(path.join(skillDir,'container_tools/artifact_tool_utils.mjs')).href) : null;
const family = 'Calibri';
const fontPolicy = {basis:'design', families:[family]};
const presentation = Presentation.create({slideSize:{width:1280, height:720}});
const navy='#122D47', teal='#087879', orange='#AE4623', ink='#213D53', gray='#496478',
  pale='#EAF5F4', paper='#FFFFFF', light='#D7E9F0', mint='#65D1C4';
const blank = {style:'solid', width:0, fill:'none'};
const number = (x,k=0)=>Number(x).toLocaleString('en-US', {minimumFractionDigits:k, maximumFractionDigits:k});
const pct = (x,k=1)=>number(x*100,k)+'%';
const delta = (x,k=0)=>(x>0?'+':'')+number(x,k);
const group = key=>key==='long_life'?'Long shelf life':'Short shelf life';
const method = key=>({lightgbm:'LightGBM', seasonal_naive:'Weekly repetition', ma7:'7-day mean', ma28:'28-day mean',
                      ets:'Holt-Winters', ets_damped:'Damped Holt-Winters'})[key];
const {settings, source, simulation, categories, eda, clean, model, monitor, metrics, policies, site, demo} = data;
const winner=metrics.find(r=>r.model===model.champion), baseline=metrics.find(r=>r.model===model.baseline);
const goal = pct(settings.service_target, 0);
const demoDate = new Date(demo.origin+'T00:00:00Z').toLocaleDateString('en-GB',
  {day:'numeric', month:'short', year:'numeric',timeZone:'UTC'});
const improvement = 1-winner.mae/baseline.mae;
function change(amt, unit){
  if(Math.abs(amt)<1e-8) return 'the same number of '+unit;
  return number(Math.abs(amt))+' '+(amt>0?'more ':'fewer ')+unit;
}
const order = demo.order;
const chartOwners=[], tableOwners=[];

function text(s,name,str,x,y,w,h,size,color=ink,bold=false,alignment='left') {
  const obj=s.shapes.add({name,geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:blank});
  obj.text=String(str);
  obj.text.style={typeface:family,fontSize:size,color,bold,alignment,verticalAlignment:'middle',
    insets:{left:0,top:0,right:0,bottom:0},wrap:'square',autoFit:'none'};
  return obj;
}
function page(title,notes,sourceNote,bg=paper) {
  const s=presentation.slides.add();
  s.background.fill=bg;
  const n=presentation.slides.items.length;
  if(title) {
    text(s,'Slide title',title,68,36,1110,83,48,bg===navy?paper:navy,true);
    text(s,'Page number',String(n).padStart(2,'0'),1186,53,40,42,21,bg===navy?mint:teal,true,'right');
  }
  if (!data.presenters?.[n]) throw new Error('Missing presenter for slide '+n);
  s.speakerNotes.text='Proposed presenter '+data.presenters[n]+'\n\n'+notes+'\n\nSources: '+sourceNote;
  return s;
}
function note(s,str,color=teal){
  text(s,'Interpretation',str,70,594,1145,86,26,color,true);
}
function subject(s,str,x,y,w){
  text(s,'Subject',str,x,y,w,48,30,teal,true);
}
function body(s,str,x,y,w,h,size=28){
  text(s,'Explanation',str,x,y,w,h,size,ink);
}
function table(s,rows,x,y,widths,rowHeight,{leftCols=1,font=25,focus=-1}={}) {
  const cols=widths.length;
  const width=widths.reduce((a,b)=>a+b,0);
  const tbl=s.tables.add({rows:rows.length,columns:cols,left:x,top:y,width,
    height:rowHeight*rows.length,columnWidths:widths,values:rows});
  tableOwners.push(presentation.slides.items.length);
  tbl.styleOptions={headerRow:false,bandedRows:false,firstColumn:false};
  tbl.borders.assign({style:'solid',width:1,fill:'#D3E1E6'});
  rows.forEach((row,i)=>{
    tbl.rows[i].height=rowHeight;
    row.forEach((_,j)=>{
      const c=tbl.getCell(i,j);
      c.fill=i===0?navy:i===focus?pale:paper;
      c.anchor='center';
      c.margins={left:15,right:15,top:4,bottom:4};
      c.text.style={typeface:family,fontSize:i===0?font-1:font,bold:!i||!j||i===focus,
        color:i===0?paper:i===focus?teal:ink,alignment:j<leftCols?'left':'right',verticalAlignment:'middle'};
    });
  });
  return tbl;
}
function chart(s,kind,title,labels,series,options={}) {
  const {min=0,max,step,format='#,##0',valueLabels=false,left=64,top=158,width=727,height=396}=options;
  chartOwners.push(presentation.slides.items.length);
  const font={typeface:family,fontSize:20,fill:ink};
  const obj=s.charts.add(kind,{
    position:{left,top,width,height},title,titlePlacement:'aboveChart',
    titleTextStyle:{...font,fontSize:25,bold:true,fill:navy}, categories:labels,
    series:series.map(row=>({...row,values:row.values.map(x=>Number(x.toFixed(7)))})),
    hasLegend:series.length>1,legend:{position:'bottom',textStyle:font},
    ...(kind==='bar'?{barOptions:{direction:'column',grouping:'clustered',gapWidth:65}}:
      {lineOptions:{smooth:false}}),
    xAxis:{textStyle:font,tickLabelPosition:'low', line:{width:1,fill:'#A9BBC6'}},
    yAxis:{min,...(max!=null?{max}:{}),...(step?{majorUnit:step}:{}),numberFormatCode:format,textStyle:font,
      majorGridlines:{style:'solid',width:1,fill:'#DCE5EB'}},
    dataLabels:{showValue:valueLabels,position:'outEnd',numberFormatCode:format,
      textStyle:{...font,bold:true,fontSize:21}},chartFill:paper,chartLine:blank,plotAreaLine:blank,
  });
  if (skill) skill.applyPresentationChartFont(obj,{fontFamily:family});
  return obj;
}
function line(name,values,color,width=4){
  return {name,values,fill:color,line:{fill:color,width,style:'solid'},smooth:false,marker:{symbol:'none'}};
}

// 1. Title
{
  const s=page(null,'A retail planner reviews each store and category every seven days. We evaluate whether demand forecasts lead to affordable improvements in stock availability.',
    'Business Analytics group project brief. Rossmann Store Sales, '+source.url,navy);
  text(s,'Course','Business Analytics',76,101,1080,54,32,mint,true);
  text(s,'Title','Demand forecasting for\nFMCG replenishment',70,194,1150,237,92,paper,true);
  text(s,'Subtitle',`A weekly ordering study across ${source.stores.length} Rossmann stores`,76,491,1090,80,35,light);
}

// 2. Planner's decision
{
  const s=page('The weekly ordering decision',
    'A planner reviews stock after Friday close. The new order reaches the store only after the supplier lead time. Stock already available or due to arrive must cover the intervening days. Any unsold units can expire.',
    'Business Analytics group project brief, section 1. Project configuration in base.yaml and simulation.yaml.');
  text(s,'Question','How much should each store order for the next delivery?',70,182,650,258,57,navy,true);
  subject(s,'Ordering too little',776,162,425);
  body(s,'When shelves run empty, the store loses sales and recorded sales understate demand.',776,211,435,126,27);
  subject(s,'Ordering too much',776,366,425);
  body(s,'Extra stock ties up cash. Products with a short shelf life may expire before they sell.',776,417,435,125,27);
  note(s,`Each Friday, the planner reviews ${simulation.series} combinations of stores and product groups.`);
}

// 3. Measures of service and cost
{
  const s=page('How the planner measures service',
    'A single unfilled unit makes a weekly cycle fail. Fill rate measures the fraction of units supplied, so it can look strong even when many weeks contain a shortage. We pool only complete observed weeks when comparing policies.',
    'Project KPI definitions, config/base.yaml, config/inventory.yaml and src/fmcg/policy.py.');
  text(s,'Target',goal,69,168,365,159,132,teal,true);
  body(s,'Target share of weekly cycles with no unmet demand',75,339,355,152,32);
  table(s,[['Measure','Calculation'],['Fill rate','Units sold ÷ units demanded'],
     ['Stockout rate','Open days with a shortage ÷ open days'],
     ['Inventory cost','Holding cost plus expiry and shortage costs']],475,181,[206,526],83,{leftCols:2,font:24});
  note(s,`Among policies that reach ${goal}, we choose the least costly. If none qualify, we rank them by service first, then by cost.`);
}

// 4. Observations
{
  const s=page('What the Rossmann records tell us',
    `The original file contains ${number(source.source_rows)} daily records. The selection uses only the first ${source.required_days} days of store coverage. We sample ${source.stores_per_type} eligible stores of each type with seed ${source.seed}. Results describe this cohort.`,
    'Kaggle Rossmann Store Sales, '+source.url+'. Cohort counts from source_manifest.json and simulation_checks.json.');
  text(s,'Source records', number(source.rows),65,171,570,132,105,teal,true);
  body(s,'Observed daily store records',72,311,530,67,33);
  body(s,'January 2013 to July 2015',72,400,525,68,28);
  subject(s,`${source.stores.length} stores across four store types`,671,173,545);
  body(s,'The data include daily turnover, promotions, holidays and opening status.',671,223,530,122);
  subject(s,'What the data omit',671,369,535);
  body(s,'Rossmann does not report category sales in units, shelf inventory or delivery times.',671,422,535,126);
  note(s,`Splitting each store’s turnover across two product groups gives ${number(simulation.rows)} daily records.`);
}

// 5. Simulation assumptions
{
  const s=page('How we estimated category demand',
    `We allocate store turnover using complementary category shares. The shares vary by store, weekday, promotion and a seasonal weather proxy. Division by the discounted unit price produces estimated demand. Rounding changes the reconstructed value by at most half a unit price. The scenario adds ${simulation.extra_promo_store_days} promotional store-days.`,
    'config/simulation.yaml, simulation_checks.json and src/fmcg/simulation.py.');
  body(s,'For each store and day, we divided each group’s share of turnover by its estimated selling price and rounded to whole units.',70,128,1135,105,30);
  table(s,[['Product group','List price','Discount','Lead time','Shelf life'],
    ...['short_life','long_life'].map(k=>{
      const c=categories[k];
      return [group(k),number(c.price,2),c.discount.map(v=>pct(v,0)).join(' to '),
              c.lead_days.join(' to ')+' days',c.shelf_days+' days'];
    })],70,282,[279,171,233,234,221],83,{font:27});
  note(s,'Prices and costs use simulated currency. A real order requires actual supplier records.');
}

// 6. Exploratory analysis
{
  const s=page('Weekly patterns and promotion days',
    `The chart shows one series through ${eda.development_end}. Its lag-seven autocorrelation is ${number(eda.acf_7,2)}, rising to ${number(eda.acf_14,2)} at lag fourteen. We compared promotions within ${number(eda.matched_groups)} matching groups of store, category and weekday. Promotion and discount rules partly determine demand in the simulation.`,
    'Development-period analysis in eda_summary.json, eda_correlations.csv and eda_promo_matched.csv.');
  chart(s,'bar',`Autocorrelation by lag in days, store ${eda.sample_store}`,data.acf.map((_,i)=>String(i+1)),
    [{name:'Autocorrelation',values:data.acf,fill:'#87B2C5',points:[6,13].map(idx=>({idx,fill:teal}))}],
    {min:-.6,max:1,step:.2,format:'0.0',height:405});
  subject(s,group(eda.sample_category),834,155,371);
  body(s,'Of the 14 lags shown, demand correlates most strongly at 7 and 14 days.',834,210,376,146,26);
  text(s,'Matched promotion gap',delta(eda.median_promo_gap)+' units',831,381,370,75,49,orange,true);
  body(s,'Median gap on promotion days after matching stores, groups and weekdays.',834,456,378,104,24);
  note(s,'The weekly pattern supports a seven-day benchmark. Pricing assumptions affect the promotion gap.');
}

// 7. Cleaning and features
{
  const s=page('When zero sales hide unmet demand',
    `The selected panel contained ${clean.missing_days_filled} missing days and ${clean.exact_duplicates_removed} exact duplicates. We excluded ${number(clean.invalid_history_origins)} issue rows without a full history. The experiment compares two LightGBM models against the same simulated demand. One model learns from sales history and labels. The other learns from demand.`,
    'cleaning.json, feature_dictionary.csv and sales_proxy_metrics.csv.');
  text(s,'Hidden demand',number(clean.zero_sales_with_demand),65,159,510,135,106,orange,true);
  body(s,'daily records with zero sales despite demand at an open store',72,305,475,132,32);
  subject(s,'Stockouts and closures',619,162,570);
  body(s,`We flagged ${number(clean.simulated_stockout_days)} days with unmet demand and kept closed days separate.`,619,219,559,119);
  subject(s,'Forecast inputs',619,365,570);
  body(s,'We use the last 28 days of demand, plus upcoming holidays and planned promotions.',619,414,559,133);
  note(s,`Training on sales instead of demand ${data.proxy.sales>=data.proxy.demand?"raised":"lowered"} mean absolute error by ${number(Math.abs(data.proxy.sales-data.proxy.demand),1)} units.`);
}

// 8. Selection
{
  const s=page('How we selected the forecast model',
    `Four issue dates from 17 October to 28 November 2014 create four consecutive 14-day validation windows. Each fit learns transformations from earlier labels only. We rotate the sampled training weekday using an eight-day stride for the grid search. The final fit uses daily issue dates. The winning validation MAE is ${number(data.validation[0].mae,2)} units.`,
    'validation_metrics.csv, grid_search.csv, selection_windows.csv and selection.json.');
  table(s,[['Forecast method','What the planner tests'],
    ['Weekly repetition','Reuse the previous week’s demand profile.'],
    ['Moving averages','Use a 7-day or 28-day average on open days.'],
    ['Holt-Winters','Model weekly seasonality with and without a damped trend.'],
    ['LightGBM',`Compare ${data.grid} settings across all stores and horizons.`]],
    70,149,[315,823],77,{leftCols:2,font:26});
  note(s,`${method(model.champion)} had the lowest mean absolute error across four 14-day validation periods.`);
}

// 9. Unseen target dates
{
  const s=page(`${method(model.champion)} cut forecast error by ${pct(improvement)}`,
    `The test uses ${number(winner.n)} estimates per model for targets from 30 May through 31 July 2015. Predictions from adjacent issue dates overlap. Mean absolute percentage error uses the ${number(winner.mape_n)} positive demand labels only. ${method(model.champion)} recorded a bias of ${delta(winner.bias,2)} units, defined as actual demand minus forecast.`,
    'test_metrics.csv and model_manifest.json.');
  chart(s,'bar','Mean absolute error in units', [method(model.baseline), method(model.champion)],
    [{name:'Mean absolute error',values:[baseline.mae, winner.mae],fill:teal,points:[{idx:0,fill:'#7192AC'}]}],
    {format:'0.0',valueLabels:true,width:632,height:392,max:Math.ceil(Math.max(winner.mae,baseline.mae)/25)*25+25});
  table(s,[['Test metric','Weekly',method(model.champion)],
    ['RMSE',number(baseline.rmse,1),number(winner.rmse,1)],
    ['MAPE',number(baseline.mape,1)+'%',number(winner.mape,1)+'%'],
    ['WAPE',number(baseline.wape,1)+'%',number(winner.wape,1)+'%']],
    734,185,[165,144,170],72,{font:24});
  body(s,'RMSE uses units. WAPE weights errors by total demand.',740,493,463,75,23);
  note(s,`We compared ${number(winner.n)} forecasts per model across 50 overlapping 14-day windows.`);
}

// 10. Forecast uncertainty
{
  const s=page('How often did the forecast intervals cover demand?',
    `We used eight weeks of calibration targets ending 6 February 2015. On each open day we added the fifth and ninety-fifth residual percentiles for that category and horizon. The mean test interval width was ${number(winner.mean_width,1)} units. The 95% service target describes full weeks without a shortage.`,
    'calibration_metrics.csv, test_metrics.csv and test_interval_coverage.csv.');
  const values = cat=>data.intervals.filter(r=>r.category===cat).sort((a,b)=>a.horizon-b.horizon).map(r=>r.interval_coverage);
  chart(s,'line','Open-day coverage by forecast horizon in days', Array.from({length:14},(_,i)=>String(i+1)),
    [line('Long shelf life',values('long_life'),teal),line('Short shelf life',values('short_life'),orange),
      line('90% target',Array(14).fill(.9),'#7890A1',2)],{format:'0%',height:415,
        min:Math.max(0, Math.floor(10*Math.min(...data.intervals.map(r=>r.interval_coverage)))/10-.1),max:1,step:.1});
  text(s,'Realized coverage',pct(winner.interval_coverage),824,188,400,104,77,teal,true);
  body(s,`of ${number(winner.open_n)} open-day outcomes fell inside the 90% interval. It spanned ${number(winner.mean_width)} units on average.`,831,306,372,164,29);
  note(s,'Safety stock covers the 95th percentile of cumulative error over delivery and review days.');
}

// 11. Example
{
  const s=page('A weekly order for store '+demo.store,
    `At the close of ${demoDate} the planner reviews the long shelf life group. Supply takes ${demo.lead} days. The inventory position includes ${number(demo.stock)} units on hand and ${number(demo.inbound)} expected arrivals. The service uses unrounded forecasts and the calibrated safety stock. It applies pack size and any capacity or shelf life constraints.`,
    'Local POST /api/forecast, model release '+model.version+'. Inputs from the scenario ledger and safety_stock.csv.');
  table(s,[['Order calculation','Units'],
    [`${order.protection_days}-day demand forecast`,number(order.expected_demand,1)],
    ['Safety stock',number(order.safety_stock,1)],
    ['Stock on hand and inbound',number(order.inventory_position)],
    ['Order after pack rounding',number(order.quantity)]],
    69,164,[390,175],77,{font:25,focus:4});
  subject(s,`${demoDate}, long shelf life`,688,173,533);
  body(s,`The order covers ${demo.lead} days of delivery time plus the seven days until the next review.`,688,235,516,123,28);
  body(s,`The planner subtracts available and incoming stock, then rounds up to packs of ${demo.pack}.`,688,388,516,123,28);
  note(s,`With 120 additional units on hand, the recommended order changes from ${number(order.quantity)} to ${number(demo.adjusted)} units.`);
}

// 12. Economic comparison
{
  const gains = policies.map(({before,after})=>({served:after.served-before.served,cost:after.cost-before.cost,
    expiry:after.expired-before.expired, lost:after.lost-before.lost}));
  const hits=policies.filter(p=>p.after.service>=settings.service_target).length;
  const title=[`Both groups fell short of ${goal} cycle service`,`Only one group reached ${goal} cycle service`,`Both groups reached ${goal} cycle service`][hits];
  const s=page(title,
    `We tested five safety-stock multiples for two forecast rules using identical starting lots after 13 weeks of inventory simulation. We chose the policy on 16 weeks of data, then held it fixed for the eight weeks ending 24 July 2015. The comparison uses ${method(model.champion)} with a 1× buffer as the reference. Service counts complete weeks with no missed units. The cost includes 0.02 per unit held overnight, expiry at the scenario price and two units of currency per missing unit. The short shelf life policy changed expiry by ${delta(gains[1].expiry)} units.`,
    'policies.csv, choices.csv and config/inventory.yaml. All costs use simulated currency.');
  body(s,'We selected the safety stock for each product group over 16 weeks and tested those choices over the next eight weeks.',70,131,1135,91,29);
  table(s,[['Product group','Buffer','Service at 1×','New service','Cost change','Lost units¹'],
    ...policies.map(({before,after},i)=>[group(after.category),number(after.multiplier,1)+'×',pct(before.service),
      pct(after.service),delta(gains[i].cost),delta(gains[i].lost)])],
    70,253,[233,123,208,185,191,198],81,{font:24});
  text(s,'Cost basis','¹ The last two columns show changes relative to a 1× buffer. Costs use simulated currency.',72,503,1140,48,21,gray);
  note(s,`Short-life goods had ${change(gains[1].served,"fully served cycles")} and ${change(gains[1].expiry,"expired units")}.`,orange);
}

// 13. Demonstration
{
  const s=page('The replenishment dashboard',
    `Use the local Streamlit app with the API running. Open Demand Forecasting, choose store ${demo.store} and the long shelf life category on ${demoDate}. Use the original stock and inbound amounts. Compare one day with fourteen, then add 120 units to on-hand stock. Show the matching response in /api/docs. The application runs a historical planning exercise and places no purchase orders.`,
    'docs/dashboard.md, docs/api.md and local model inference under release '+model.version+'.');
  subject(s,`Store ${demo.store} on ${demoDate}`,70,154,590);
  body(s,`The dashboard shows recent sales alongside the next 14 days of estimated demand and prediction intervals.`,70,213,551,159,30);
  body(s,`The order stays at ${number(order.quantity)} units when the planner displays only tomorrow’s forecast.`,70,398,547,137,30);
  table(s,[['Display','Stock','Order'],['14 days',number(demo.stock),number(order.quantity)],
    ['1 day',number(demo.stock),number(order.quantity)],
    ['14 days',number(demo.stock+120),number(demo.adjusted)]],
    684,202,[172,179,176],76,{font:25,focus:3});
  note(s,'The dashboard calls the local API. Planners can change the stock level or case size.');
}

// 14. Monitoring
{
  const s=page('When a forecast needs investigation',
    `The 14-day rolling window requires at least seven observed outcomes per store, category and horizon. An error above the greater of 10 units or 125% of calibration MAE on two consecutive dates triggers an alert. The normal run contains ${number(monitor.normal.episodes)} alert episodes and the stress run contains ${number(monitor.shock.episodes)}. Repeated daily flags can belong to a single episode. Both runs compare the original forecasts with ${number(monitor.normal.matched)} released observations.`,
    'monitoring_summary.json and src/fmcg/monitoring.py. The demand shock is a simulated stress test.');
  chart(s,'bar','Forecast rows flagged for review',['Normal demand','Demand shock'],
    [{name:'Flagged forecasts',values:[monitor.normal.alert_rows,monitor.shock.alert_rows],fill:orange,points:[{idx:0,fill:teal}]}],
    {valueLabels:true,format:'#,##0',width:640,height:381,max:Math.ceil(monitor.shock.alert_rows/5000)*5000+2500});
  subject(s,'Stress test',755,159,434);
  body(s,'After the first week, we added 1,000 units of demand on each open day.',755,215,438,113,27);
  subject(s,'Alert threshold',755,345,438);
  body(s,'The 14-day average absolute error must exceed 125% of its reference value and 10 units for two days in a row.',755,397,456,160,26);
  note(s,'Before retraining, the planner checks for late records, promotion changes and stockouts.');
}

// 15. Decision
{
  const proceed=site?.action==='Test at this store';
  const title=proceed?`A limited pilot at store ${site.store}`:site?`Store ${site.store} needs further review`:'The evidence favors a smaller trial';
  const s=page(title,
    `We selected a pilot candidate using the initial 16 weeks. A store had to reduce shortages without increasing expiry or cost. ${site?`The later test covered ${site.cycles} weeks, of which ${site.served} had no lost units.`:'No store met the eligibility rule.'} Validate actual item sales, inventory ages, supplier receipts and costs before expanding the policy. The results depend on simulated product demand and a known promotion calendar.`,
    'pilot.json, recommendations.csv and the policy rules in src/fmcg/policy.py.',navy);
  const headline=site?`${group(site.category)} goods\n${number(site.multiplier,1)}× safety stock`:`No store met all\npilot conditions`;
  text(s,'Pilot policy',headline,70,185,618,183,51,paper,true);
  const evidence=site?`The store had ${change(site.delta_lost,"unfilled units")}. Simulated cost ${site.delta_cost<0?"fell by":site.delta_cost>0?"rose by":"held steady at"} ${number(site.delta_cost===0?site.cost:Math.abs(site.delta_cost))}. It met all demand in ${site.served} of ${site.cycles} weeks (${pct(site.service)}).`:
    'No qualifying change reduced shortages while keeping expiry and cost at or below the reference policy.';
  text(s,'Store results',evidence,74,393,535,152,28,light);
  text(s,'Next step',proceed?'Pilot conditions':'Before a field trial',714,187,476,57,33,mint,true);
  text(s,'Pilot checks',proceed?'Test one store first. Track shortages and expiry weekly. Require a cost advantage over the existing policy before expanding.':
    'Keep the current rule while reviewing delivery delays and expiry. Check the assumptions against actual store records.',714,261,483,210,31,paper);
  note(s,'The pilot should validate these estimates against actual item sales, delivery times and stock records.',mint);
}

await fs.mkdir(path.dirname(target),{recursive:true});
await fs.mkdir(scratch,{recursive:true});
const candidate=path.join(scratch,'candidate.pptx');
await (await PresentationFile.exportPptx(presentation)).save(candidate);
if(process.env.SLIDE_RENDER==='1') {
  for(const [i,s] of presentation.slides.items.entries()){
    const img=await presentation.export({slide:s,format:'png',scale:1});
    await fs.writeFile(path.join(scratch,`page-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await img.arrayBuffer()));
  }
}
if (skill) {
  const helper=name=>path.join(skillDir,'container_tools',name);
  await skill.finalizePresentation({
    workspaceDir:workspace, candidatePath:candidate, finalPath:target, explicitTotalSlideCount:15,
    pythonExecutable:process.env.RUNTIME_PYTHON || python,
    integrityValidatorPath:helper('inspect_presentation_package_integrity.py'),
    layoutValidatorPath:helper('inspect_presentation_layout_geometry.py'),
    layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit',
      ...tableOwners.flatMap(i=>['--require-native-table-slide', String(i)])],
    requiredNativeTableOwnerSlides:tableOwners,requiredNativeChartOwnerSlides:chartOwners,
    materializeLiteralChartWorkbooks:true,fontPolicy,verifyArtifactToolImport:true,
    receiptPath:path.join(scratch,path.basename(target)+'.validation.json')
  });
} else {
  await fs.copyFile(candidate,target);
}
console.log(`Wrote ${presentation.slides.items.length} slides to ${target}`);
