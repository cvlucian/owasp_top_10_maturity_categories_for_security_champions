// Included only in the public build. Never read or write session or exercise data.
const appearanceStore = {
 key: 'sca.theatre.3',
 get(){try{return JSON.parse(window.localStorage.getItem(this.key))}catch{return null}},
 set(look){
  try{
   if(look)window.localStorage.setItem(this.key,JSON.stringify(look));
   else window.localStorage.removeItem(this.key);
   return true
  }catch{return false}
 }
};
