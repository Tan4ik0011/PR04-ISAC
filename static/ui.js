const get = id => document.getElementById(id);
const remote = location.hostname.endsWith(".github.io");
const examples = {
  median_coverage:"Для трёх независимых наблюдений интервал от минимума до максимума должен возвращать фактическое покрытие 0.75. Подбери три разных положительных целых числа.",
  decision:"Результат с ровно 15 валидными замерами должен пройти проверку минимального количества."
};
get("ticket").value=examples.median_coverage;
get("profile").onchange=()=>{get("ticket").value=examples[get("profile").value];};
get("info").textContent=remote?"Живая генерация загружает модель на ваше устройство (несколько ГБ) и требует WebGPU. Быстрый пример загружает только Python.":"Живая генерация использует сервер Qwen, подключённый к API приложения.";
let pyPromise, modelPromise, fileURL;
async function python(){
  if(!pyPromise) pyPromise=(async()=>{
    const {loadPyodide}=await import("https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.mjs");
    const py=await loadPyodide({indexURL:"https://cdn.jsdelivr.net/pyodide/v0.27.7/full/"});
    const src=await (await fetch("./source.json")).json();
    py.FS.mkdirTree("/app/Backend");
    for(const [name,code] of Object.entries(src)) py.FS.writeFile("/app/"+name,code);
    py.runPython("import sys; sys.path.insert(0,'/app')\nfrom propose import render, parse, FORMATS");
    return py;
  })().catch(e=>{pyPromise=undefined;throw e;});
  return pyPromise;
}
async function webModel(){
  if(!navigator.gpu) throw Error("Браузер не предоставляет WebGPU. Используйте быстрый пример или локальный API.");
  if(!modelPromise) modelPromise=(async()=>{
    const {CreateMLCEngine,prebuiltAppConfig}=await import("https://esm.run/@mlc-ai/web-llm@0.2.89");
    return await CreateMLCEngine("Qwen2.5-Coder-7B-Instruct-q4f16_1-MLC",{appConfig:{...prebuiltAppConfig,cacheBackend:"indexeddb"},initProgressCallback:r=>get("status").textContent=r.text});
  })().catch(e=>{modelPromise=undefined;throw e;});
  return modelPromise;
}
async function run(demo){
  const profile=demo?"median_coverage":get("profile").value;
  const text=get("ticket").value.trim();
  if(!demo&&!text) return;
  for(const id of ["demo","generate"])get(id).disabled=true;
  get("code").hidden=get("download").hidden=true;
  get("status").textContent="Подготовка проверки…";
  try{
    let code, summary;
    if(!demo&&!remote){
      const res=await fetch("./api/tests",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({profile,text})});
      const job=await res.json();
      if(!res.ok)throw Error("API: "+(job.status||res.status));
      code=job.pytest;summary="Тест подготовлен · "+job.seconds+" с";
    }else{
      const py=await python();py.globals.set("profile",profile);
      if(demo){
        get("profile").value=profile;get("ticket").value=examples[profile];
        const example=await (await fetch("./example.json")).json();
        py.globals.set("raw",example.response);
        code=py.runPython("render(profile, parse(raw))");
        py.globals.set("generated_test",code);
        py.runPython("ns={}\nexec(generated_test,ns)\nns['test_actual_coverage_for_three_observations']()");
        summary="Сохранённый ответ Qwen · тест прошёл на исправленном ISAC";
      }else{
        const model=await webModel();
        const messages=[{role:"system",content:"Generate only JSON. "+py.runPython("FORMATS[profile]")},{role:"user",content:text}];
        for(let i=1;i<=3;i++){
          get("status").textContent="Попытка "+i+" из 3";
          const reply=await model.chat.completions.create({messages,temperature:0,max_tokens:256});
          const raw=reply.choices[0].message.content;py.globals.set("raw",raw);
          try{code=py.runPython("render(profile, parse(raw))");break;}
          catch(e){messages.push({role:"assistant",content:raw},{role:"user",content:"Invalid candidate. Check the format and expected value."});}
        }
        if(!code)throw Error("За три попытки проверенный кандидат не получен.");
        summary="Новый ответ Qwen прошёл проверку профиля";
      }
    }
    get("code").textContent=code;get("code").hidden=false;
    if(fileURL)URL.revokeObjectURL(fileURL);
    fileURL=URL.createObjectURL(new Blob([code],{type:"text/plain"}));
    get("download").href=fileURL;get("download").hidden=false;
    get("status").textContent=summary;
  }catch(e){get("status").textContent=e.message;}finally{for(const id of ["demo","generate"])get(id).disabled=false;}
}
get("demo").onclick=()=>run(true);get("generate").onclick=()=>run(false);

