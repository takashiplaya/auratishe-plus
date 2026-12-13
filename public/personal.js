/* AURA Personal Space 0.7.3 — per-user preferences; no change to public analytics */
(()=>{'use strict';
 const defaults=()=>({virtual_stake:200,default_period:'all'});
 const key=(s,t='')=>JSON.stringify([s,t]);
 const periods=['all','day','week','month','year'];
 const rub=n=>Number(n).toLocaleString('ru-RU',{style:'currency',currency:'RUB',maximumFractionDigits:2});
 class Personal {
  constructor(change){this.change=change;this.reset();}
  reset(){this.generation=(this.generation||0)+1;this.client=null;this.user=null;this.ready=false;this.loading=false;this.error='';this.prefs=defaults();this.favorites=new Map();this.pending=false;}
  clear(){this.reset();this.change();}
  async connect(client,user){
   if(this.user===user.id&&(this.ready||this.loading))return;
   this.reset();const g=this.generation;this.client=client;this.user=user.id;this.loading=true;this.change();
   try{const [p,f]=await Promise.all([client.from('aura_user_preferences').select('virtual_stake,default_period').eq('user_id',user.id).maybeSingle(),this.readFavorites(client,user.id)]);if(g!==this.generation)return;if(p.error)throw p.error;if(f.error)throw f.error;this.prefs=p.data||defaults();this.favorites=new Map((f.data||[]).map(x=>[key(x.sport,x.tournament),x]));this.ready=true;}
   catch(e){if(g===this.generation)this.error='Не удалось загрузить личные настройки. Обнови страницу.';}
   finally{if(g===this.generation){this.loading=false;this.change();}}
  }
  async readFavorites(client,id){let all=[];for(let start=0;;start+=500){const r=await client.from('aura_user_favorites').select('sport,tournament').eq('user_id',id).order('sport').order('tournament').range(start,start+499);if(r.error)return r;all.push(...r.data);if(r.data.length<500)return {data:all,error:null};}}
  has(s,t=''){return this.favorites.has(key(s,t));}
  async toggle(s,t=''){
   if(!this.ready||this.pending)return;const g=this.generation,id=this.user,client=this.client,k=key(s,t),exists=this.has(s,t);this.pending=true;this.error='';this.change();
   try{const r=exists?await client.from('aura_user_favorites').delete().eq('user_id',id).eq('sport',s).eq('tournament',t):await client.from('aura_user_favorites').insert({user_id:id,sport:s,tournament:t});if(g!==this.generation)return;if(r.error)throw r.error;if(exists)this.favorites.delete(k);else this.favorites.set(k,{sport:s,tournament:t});}
   catch(e){if(g===this.generation)this.error='Не удалось изменить избранное. Обнови страницу и повтори.';}
   finally{if(g===this.generation){this.pending=false;this.change();}}
  }
  async save(stake,period){if(!this.ready||this.pending)return false;if(!Number.isInteger(stake)||stake<1||stake>100000||!periods.includes(period))return false;const g=this.generation,id=this.user;this.pending=true;this.error='';this.change();try{const r=await this.client.from('aura_user_preferences').upsert({user_id:id,virtual_stake:stake,default_period:period},{onConflict:'user_id'});if(g!==this.generation)return false;if(r.error)throw r.error;this.prefs={virtual_stake:stake,default_period:period};return true;}catch(e){if(g===this.generation)this.error='Не удалось сохранить настройки. Повтори попытку.';return false;}finally{if(g===this.generation){this.pending=false;this.change();}}}
 }
 window.AuraPersonal={Personal,rub};
})();
