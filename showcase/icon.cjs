// Original flag from the race broadcast identity, adapted to the macOS icon grid.
const path=require('node:path'),fs=require('node:fs'),sharp=require('sharp');
const output=path.resolve(process.argv[2]);
fs.mkdirSync(output,{recursive:true});
const logo='<path d="M0 0h8v8H0zM8 8h8v8H8zM0 16h8v8H0zM16 0h27v8H16zM24 8h12v8H24zM16 16h13v8H16zM8 24h14v8H8z"/>';
const badge='<path d="M512 95C709 95 774 95 843 165C923 239 927 309 927 512C927 715 923 785 843 859C774 929 709 929 512 929C315 929 250 929 181 859C101 785 97 715 97 512C97 309 101 239 181 165C250 95 315 95 512 95Z"/>';
const source='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024"><defs>'+
 '<linearGradient id="base" x1=".2" x2=".82" y1="0" y2="1"><stop stop-color="#244743"/><stop offset=".38" stop-color="#0d2124"/><stop offset=".76" stop-color="#050e12"/><stop offset="1" stop-color="#15262a"/></linearGradient>'+
 '<linearGradient id="stroke" x1=".15" x2=".75" y1="0" y2="1"><stop stop-color="#71928b"/><stop offset=".37" stop-color="#203c3c"/><stop offset=".85" stop-color="#20363d"/><stop offset="1" stop-color="#3c5e61"/></linearGradient>'+
 '<linearGradient id="mint" x1="0" x2=".85" y1="0" y2="1"><stop stop-color="#c6fff2"/><stop offset=".39" stop-color="#62ffcf"/><stop offset="1" stop-color="#17be9d"/></linearGradient>'+
 '<filter id="drop" width="160%" height="160%" x="-30%" y="-30%"><feGaussianBlur stdDeviation="14"/></filter></defs>'+
 '<g fill="#040c11" opacity=".30" filter="url(#drop)" transform="translate(0,15)">'+badge+'</g>'+
 '<g fill="url(#base)" stroke="url(#stroke)" stroke-width="6">'+badge+'</g>'+
 '<g transform="translate(316,312) skewX(-15) scale(13)" fill="#02201b" opacity=".86">'+logo+'</g>'+
 '<g transform="translate(316,303) skewX(-15) scale(13)" fill="url(#mint)">'+logo+'</g></svg>';
(async()=>{
for(const sz of [16,32,128,256,512])for(const scalar of [1,2]){
 const pixels=sz*scalar,file='icon_'+sz+'x'+sz+(scalar===2?'@2x':'')+'.png';
 await sharp(Buffer.from(source)).resize(pixels,pixels).png().toFile(path.join(output,file));
}
})().catch(e=>{console.error(e);process.exitCode=1});
