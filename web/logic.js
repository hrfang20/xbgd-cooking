export function allocate(candidates, counts) {
  const allocation = new Map();
  function assign(i, visited) {
    for(const key of candidates[i] || []) {
      if(visited.has(key)||!(counts[key]>0)) continue;
      visited.add(key);
      const slots=allocation.get(key)||[]; allocation.set(key,slots);
      if(slots.length<counts[key]) {slots.push(i);return true;}
      for(const prior of [...slots]) if(assign(prior,visited)){slots.splice(slots.indexOf(prior),1);slots.push(i);return true;}
    }
    return false;
  }
  candidates.map((c,i)=>i).filter(i=>candidates[i]!==null).sort((a,b)=>candidates[a].length-candidates[b].length).forEach(i=>assign(i,new Set()));
  const assigned=new Set([...allocation.values()].flat());
  return {enough:assigned.size===candidates.length&&candidates.every(c=>c!==null),slots:candidates.map((c,i)=>({special:c===null,allocated:assigned.has(i),available:(c||[]).reduce((n,k)=>n+(counts[k]||0),0)}))};
}
