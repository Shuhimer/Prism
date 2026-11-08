/** Decimal comparison without converting precise text to an IEEE number. */
function parts(value:unknown){
 if(typeof value!=='string'&&typeof value!=='number')return null;
 if(typeof value==='number'&&!Number.isFinite(value))return null;
 const match=String(value).trim().match(/^([+-]?)(\d+(?:\.\d*)?|\.\d+)(?:[eE]([+-]?\d+))?$/);
 if(!match)return null;
 const [whole,fraction='']=match[2].split('.');let digits=(whole+fraction).replace(/^0+/,'');
 if(!digits)return {sign:0,digits:'0',exponent:0};
 const trailing=digits.length-digits.replace(/0+$/,'').length;digits=digits.slice(0,digits.length-trailing);
 const exponent=Number(match[3]||0)-fraction.length+trailing;
 if(!Number.isSafeInteger(exponent))return null;
 return {sign:match[1]==='-'?-1:1,digits,exponent};
}
export function compareNumericCells(left:unknown,right:unknown):number|null{
 const a=parts(left),b=parts(right);if(!a||!b)return null;
 if(a.sign!==b.sign)return a.sign<b.sign?-1:1;if(!a.sign)return 0;
 const magnitude=a.digits.length+a.exponent-(b.digits.length+b.exponent);
 if(magnitude)return (magnitude<0?-1:1)*a.sign;
 const length=Math.max(a.digits.length,b.digits.length),x=a.digits.padEnd(length,'0'),y=b.digits.padEnd(length,'0');
 return (x<y?-1:x>y?1:0)*a.sign;
}
