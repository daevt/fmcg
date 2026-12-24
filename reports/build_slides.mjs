/**
 * Build the local PowerPoint from the project's latest measured results.
 * Run from the repository root after notebook 23 on the research profile. No network access is needed.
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
  const links = [
    ['Synthetic dashboard', 'https://fmcg-planning-demo.onrender.com/', 78, 317],
    ['API explorer', 'https://fmcg-planning-demo.onrender.com/api/docs', 420, 211],
    ['Research code', 'https://github.com/daevt/fmcg/tree/role/ba-main', 670, 255],
  ];
  for (const [label, uri, x, width] of links) {
    text(s,label,label,x,604,width,48,26,mint,true).hyperlink={uri,isExternal:true};
  }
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
    'A single unfilled unit makes a weekly cycle fail. Fill rate measures the fraction of units supplied, so it can look strong even when many weeks contain a shortage. We count complete weeks for each store and product group. During selection, each group must stay within the number of expired units under the standard reserve.',
    'Project KPI definitions, config/base.yaml, config/inventory.yaml and src/fmcg/policy.py.');
  text(s,'Target',goal,69,168,365,159,132,teal,true);
  body(s,'Target share of weekly cycles with no unmet demand',75,339,355,152,32);
  table(s,[['Measure','Calculation'],['Fill rate','Units sold ÷ units demanded'],
     ['Stockout rate','Open days with a shortage ÷ open days'],
     ['Inventory cost','Holding, expiry, shortages and delivery fees']],475,181,[206,526],83,{leftCols:2,font:24});
  note(s,`We limit expiry to the standard policy’s level and seek the lowest cost at ${goal} service for each group. If needed, we maximize service within that limit.`);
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
    'test_predictions.parquet, the rolling Holt-Winters benchmark in fmcg.performance and model_manifest.json.');
  const methods=[baseline, data.decisions.scores.find(row=>row.model==='ets'), winner];
  chart(s,'bar','Mean absolute error in units', methods.map(row=>method(row.model)),
    [{name:'Mean absolute error',values:methods.map(row=>row.mae),fill:teal,points:[{idx:0,fill:'#7192AC'},{idx:1,fill:orange}]}],
    {format:'0.0',valueLabels:true,width:632,height:392,max:Math.ceil(Math.max(winner.mae,baseline.mae)/25)*25+25});
  table(s,[['Model','RMSE','MAPE'],
    ...methods.map(row=>[method(row.model),number(row.rmse,1),number(row.mape,1)+'%'])],
    726,185,[231,125,132],72,{font:23,focus:3});
  body(s,'RMSE uses units. MAPE excludes days with zero demand.',735,493,470,75,23);
  note(s,`We compared ${number(winner.n)} forecasts per model across 50 overlapping 14-day windows.`);
}

// 10. Forecast uncertainty
{
  const s=page('How often did the forecast intervals cover demand?',
    `We used eight weeks of calibration targets ending 6 February 2015. We compared residual percentiles with conformal intervals based on scaled absolute forecast errors. The first calibration block ended on 9 January 2015. On the second block we prioritized methods within two percentage points of 90% coverage, then minimized the interval score. When neither qualified, we chose the closest coverage. The conformal method won ${data.methods.conformal||0} of 28 product group and horizon comparisons. Coverage with the original intervals was ${pct(data.original.interval_coverage)}. The mean test interval width was ${number(winner.mean_width,1)} units. The 95% service target describes full weeks without a shortage.`,
    'interval_selection.csv, interval_comparison.csv, test_metrics.csv and test_interval_coverage.csv.');
  const values = cat=>data.intervals.filter(r=>r.category===cat).sort((a,b)=>a.horizon-b.horizon).map(r=>r.interval_coverage);
  chart(s,'line','Open-day coverage by forecast horizon in days', Array.from({length:14},(_,i)=>String(i+1)),
    [line('Long shelf life',values('long_life'),teal),line('Short shelf life',values('short_life'),orange),
      line('90% target',Array(14).fill(.9),'#7890A1',2)],{format:'0%',height:415,
        min:Math.max(0, Math.floor(10*Math.min(...data.intervals.map(r=>r.interval_coverage)))/10-.1),max:1,step:.1});
  text(s,'Realized coverage',pct(winner.interval_coverage),824,188,400,104,77,teal,true);
  body(s,`of ${number(winner.open_n)} open-day outcomes fell inside the 90% interval. It spanned ${number(winner.mean_width)} units on average.`,831,306,372,164,29);
  note(s,`${winner.interval_coverage>.92?'Coverage exceeded the 90% target.':winner.interval_coverage<.88?'Coverage fell below the 90% target.':'Coverage was near the 90% target.'} The reserve uses a separate measure of cumulative forecast error.`);
}

// 11. Example
{
  const s=page('A weekly order for store '+demo.store,
    `At the close of ${demoDate} the planner reviews the long shelf life group. Supply takes ${demo.lead} days. The inventory position includes ${number(demo.stock)} units on hand and ${number(demo.inbound)} expected arrivals. In the Demand Forecasting view, compare a 14-day display with a one-day display. Both show the same order under the standard reserve. The service uses unrounded forecasts and the calibrated safety stock. It applies pack size and any capacity or shelf life constraints.`,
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
  const {reference,category,store}=policies;
  const {service,solver}=data;
  const hits=Object.values(service).filter(v=>v>=settings.service_target).length;
  const siteOnly=solver.short_life;
  const s=page('Eight weeks of inventory decisions',
    `We selected a reserve for every store and product group using the first 16 weeks, then tested the fixed choices for eight weeks through 24 July 2015. A mixed-integer program checked five reserve levels and a one-day reduction in delivery time for short-life goods. Expiry could not exceed the reference count for either group during selection. The best short-life result under that constraint was ${siteOnly.served} of ${siteOnly.cycles} weeks, against a requirement of ${siteOnly.required_served}. We simulated ${store.express_orders} faster deliveries in the test. The comparison assumes no extra delivery fee. Service is the share of complete weekly cycles with no missed demand. Costs include holding, expiry and shortages.`,
    'store_evaluation.csv, store_solver.csv and config/inventory.yaml. Monetary amounts use simulated currency.');
  body(s,'We compared a standard reserve with rules chosen by product group and by store. The store rules also allowed faster deliveries for goods with a short shelf life.',70,127,1133,92,28);
  table(s,[['Ordering rule','Service','Unfilled units','Expired units','Total cost'],
    ...[['Standard reserve (1×)',reference],['By product group',category],['By store and group',store]].map(([name,r])=>
      [name,pct(r.service),number(r.lost),number(r.expired),number(r.cost)])],
    70,246,[321,157,224,220,216],65,{font:25,focus:3});
  text(s,'Cost basis','Costs use simulated currency and exclude setup costs and extra fees for faster deliveries.',71,515,1138,46,22,gray);
  note(s,`Service under the store rules reached ${pct(service.long_life)} for long-life goods and ${pct(service.short_life)} for short-life goods. ${['Both fell below','One fell below','Both met'][hits]} the ${goal} target.`,hits===2?teal:orange);
}

// 13. Demonstration
{
  const {economics:e}=data;
  const s=page('How setup costs affect the return',
    `Open Financial Analysis and the What-if Simulator. Compare each store with the standard reserve. Count the setup charge once per store even when both groups change. Across ${e.stores} stores, an assumed cost of ${number(e.cost)} each totals ${number(e.invested)}. Net savings equal the reduction in operating cost less setup costs. The return divides net savings by setup costs. In this eight-week scenario the break-even setup budget is ${number(e.gross/e.stores,2)} per participating store, assuming no fee for faster delivery. The local research run uses Rossmann data. The synthetic demonstration uses separate data, so its values differ from this research example.`,
    'finance.csv, store_evaluation.csv, store_grid.csv and the budget solver in fmcg.budget.');
  text(s,'Operating savings',number(e.gross),66,163,440,117,89,teal,true);
  body(s,`in simulated operating savings over eight weeks across ${e.stores} stores that changed their orders.`,
    72,283,427,168,29);
  body(s,'The setup break-even point is '+number(e.gross/e.stores,2)+' per store with free early delivery.',72,462,425,92,25);
  table(s,[['Setup per store','Net savings','Return'],
     ...e.scenarios.map(v=>[number(v.fee),number(v.net),v.roi==null?'N/A':pct(v.roi)])],
    548,175,[247,216,198],79,{font:25,focus:2});
  text(s,'Fee assumption','All amounts use simulated currency.',551,504,657,46,23,gray);
  const plan=data.decisions.plan;
  note(s,`With setup costs included in selection, the plan changed ${plan.changed_stores} stores. It reached ${pct(plan.service)} service and recorded net savings of ${number(plan.net,2)} over eight weeks.`,orange);
}

// 14. Monitoring
{
  const {trial:t}=data;
  const changeText = t.mae_gain==null ? 'The trial needs more observations.' :
    `Retraining ${t.mae_gain>=0?'reduced':'increased'} mean absolute error by ${pct(Math.abs(t.mae_gain))}. We require at least a 5% reduction.`;
  const s=page('When should the team replace the model?',
    `Use Model Monitoring to replay a day or import a CSV of sales. Check missing dates and the release cutoff before reviewing alert history. The 14-day rolling window requires seven observations. A mean absolute error above both 10 units and 125% of the calibration value for two consecutive days triggers a review. We counted ${number(monitor.normal.episodes)} normal and ${number(monitor.shock.episodes)} stress episodes. Several flagged predictions can belong to one episode. We trained the candidate through ${t.cutoff} and compared ${number(t.champion.n)} forecasts per model. The comparison uses the same demand, inventory and reserve. A replacement also requires no increase in weighted error or cost, no drop in service and human approval.`,
    'monitoring_summary.json, model_comparison.json and the local retraining trial.');
  chart(s,'bar','Forecasts flagged for review',['Normal demand','Demand shock'],
    [{name:'Flagged forecasts',values:[monitor.normal.alert_rows,monitor.shock.alert_rows],fill:orange,points:[{idx:0,fill:teal}]}],
    {valueLabels:true,format:'#,##0',width:640,height:381,max:Math.ceil(monitor.shock.alert_rows/5000)*5000+2500});
  subject(s,'Demand shock',755,148,441);
  body(s,'After the first week, we added 1,000 units of demand on each open day.',755,205,438,117,27);
  subject(s,'Retraining trial',755,345,438);
  body(s,changeText,755,399,450,145,26);
  note(s,t.status==='pending_approval'?'The candidate met the test criteria. A reviewer must approve any switch.':
    'Keep the current model. Investigate late data, promotions and shortages when alerts persist.');
}

// 15. Decision
{
  const qualified=site.pilot && site.net>0 && site.less_lost>0 && site.extra_expiry<=0;
  const title=qualified?`A limited trial at store ${site.store}`:`Store ${site.store} needs a lower setup cost`;
  const fee=site.invested;
  const roi=site.roi==null?'No setup investment':`${pct(site.roi,2)} return`;
  const s=page(!qualified && site.net>=0 ? `A closer look at store ${site.store}` : title,
    `${site.pilot?'We chose the pilot store':'We chose an example with the highest gross savings'} on the first 16 weeks. In the next eight weeks the store served every unit in ${site.served} of ${site.cycles} weekly product-group cycles. Across both product groups it had ${change(-site.less_lost,'unfilled units')} and ${change(site.extra_expiry,'expired units')}. We assumed a single setup charge of ${number(fee)} and no surcharge for ${site.expedites} faster deliveries. The break-even setup cost equals simulated operating savings. Actual supplier terms, product margins and disposal charges could change the decision.`,
    'finance.csv and store_evaluation.csv. Eight weeks ending 24 July 2015. Both product groups combined.',navy);
  text(s,'Pilot return',roi,70,159,621,109,53,paper,true);
  text(s,'Store results',`The store saved ${number(site.gross,2)} in operating costs over eight weeks. A setup fee of ${number(fee)} left a net ${site.net<0?'loss':'gain'} of ${number(Math.abs(site.net),2)} in simulated currency.`,74,280,555,219,30,light);
  text(s,'Next step',qualified?'Conditions for a trial':'Before a trial',706,178,493,65,34,mint,true);
  text(s,'Pilot checks',`The store had ${change(-site.less_lost,'unfilled units')} and ${change(site.extra_expiry,'expired units')}. Confirm actual setup and delivery costs before changing orders.`,706,268,493,258,29,paper);
  note(s,`Setup and extra delivery fees must total less than ${number(site.gross,2)} for the trial to save money.`,mint);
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
