/** Хуудас зурагдахаас өмнө ажиллана: англи сонгосон бол <html lang>-г тавьж, hydrate болтол нууна (lib/lang.ts). */
export const LANG_SCRIPT = `try{if(localStorage.getItem("xmas2026.lang")==="en"){var d=document.documentElement;d.lang="en";d.setAttribute("data-lang-pending","");setTimeout(function(){d.removeAttribute("data-lang-pending")},3000)}}catch(e){}`;
