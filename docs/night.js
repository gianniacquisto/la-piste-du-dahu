/* Light by day, dark at night where the visitor is. Nothing else decides it: no setting, and not the device's own dark mode.
   The app carries this file in its page (skigraph/export.py), the plain pages load it. It runs before the first paint. */
{const R=Math.PI/180;
/* Where the sun stands at the moment t (ms) over a place: h its height in radians, [e, n] the way to it on the ground, as a step of length 1 to the east and the north. Good to a fraction of a degree */
self.sunOver=(t,lat,lon)=>{const d=(t-946728e6)/864e5,g=(357.529+.98560028*d)*R,l=(280.459+.98564736*d+1.915*Math.sin(g)+.02*Math.sin(2*g))*R,tilt=23.439*R,de=Math.asin(Math.sin(tilt)*Math.sin(l)),
  ha=(280.46062+360.98564737*d+lon)*R-Math.atan2(Math.cos(tilt)*Math.sin(l),Math.cos(l)),la=lat*R,e=-Math.cos(de)*Math.sin(ha),n=Math.cos(la)*Math.sin(de)-Math.sin(la)*Math.cos(de)*Math.cos(ha),m=Math.hypot(e,n)||1;
  return{h:Math.asin(Math.sin(la)*Math.sin(de)+Math.cos(la)*Math.cos(de)*Math.cos(ha)),e:e/m,n:n/m}};
/* The visitor's place, without asking for it: the city their time zone is named after */
const Z='Amsterdam 52 5,Andorra 43 2,Athens 38 24,Belgrade 45 20,Berlin 52 13,Bratislava 48 17,Brussels 51 4,Bucharest 44 26,Budapest 47 19,Chisinau 47 29,Copenhagen 56 13,Dublin 53 -6,Gibraltar 36 -5,Helsinki 60 25,Istanbul 41 29,Kiev 50 31,Kyiv 50 31,Lisbon 39 -9,Ljubljana 46 15,London 52 0,Luxembourg 50 6,Madrid 40 -4,Malta 36 14,Minsk 54 28,Monaco 44 7,Moscow 56 38,Oslo 60 11,Paris 48 3,Podgorica 42 19,Prague 50 14,Reykjavik 64 -22,Riga 57 24,Rome 42 12,San_Marino 44 12,Sarajevo 44 18,Skopje 42 21,Sofia 43 23,Stockholm 59 18,Tallinn 59 25,Tirane 41 20,Vaduz 47 10,Vatican 42 12,Vienna 48 16,Vilnius 55 25,Warsaw 52 21,Zagreb 46 16,Zurich 47 9,Canary 28 -16,Madeira 33 -17,Azores 38 -26';
/* Anywhere else the clock tells how far east they are, and the season of their summer time which half of the world they are in */
self.whereabout=()=>{let z='';try{z=Intl.DateTimeFormat().resolvedOptions().timeZone||''}catch{}const c=/^(Europe|Atlantic)\//.test(z)&&Z.split(',').find(x=>x.split(' ')[0]===z.split('/')[1]);if(c)return c.split(' ').slice(1).map(Number);
  const y=new Date().getFullYear(),a=new Date(y,0,1).getTimezoneOffset(),b=new Date(y,6,1).getTimezoneOffset();return[a>b?42:a<b?-34:20,-Math.max(a,b)/4]};
/* Night begins when dusk is over, with the sun 6 degrees under the horizon */
self.isNight=(t=Date.now(),at)=>sunOver(t,...at||whereabout()).h<-6*R;
document.documentElement.dataset.theme=isNight()?'dark':'light'}
