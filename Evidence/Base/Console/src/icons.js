const {h}=Vue

const paths = {
  profile:'M7 8a5 5 0 1010 0 5 5 0 10-10 0 M3 21v-1a6 6 0 016-6h6a6 6 0 016 6v1',
  lock:'M6 10h12a2 2 0 012 2v8a2 2 0 01-2 2H6a2 2 0 01-2-2v-8a2 2 0 012-2z M7.5 10V7a4.5 4.5 0 019 0v3 M12 15v2',
  book:'M12 6c-3-2-7-2-10-1v14c3-1 7-1 10 1 3-2 7-2 10-1V5c-3-1-7-1-10 1v14',
  coins:'M3 6a7 3 0 1014 0 7 3 0 10-14 0v5c0 1.7 3.1 3 7 3 M3 11v5c0 1.7 3 3 6 3 M17 6v3 M22 16a5.5 5.5 0 11-11 0 5.5 5.5 0 0111 0 M16.5 14v4',
  alert:'M10.3 4a2 2 0 013.4 0l8 14a2 2 0 01-1.7 3H4a2 2 0 01-1.7-3z M12 9v4 M12 17h.01',
  next:'M9 6l6 6-6 6',
  info:'M22 12a10 10 0 11-20 0 10 10 0 0120 0 M12 11v5 M12 7.5h.01',
  check:'M4 12l5 5L20 6',
  agree:'M22 12a10 10 0 11-20 0 10 10 0 0120 0 M7.5 12l3 3 6-6',
  agent:'M5 7h14a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V9a2 2 0 012-2z M12 7V3H9 M8.5 12v2 M15.5 12v2 M1 12v3 M23 12v3',
  calc:'M6 2h12a2 2 0 012 2v16a2 2 0 01-2 2H6a2 2 0 01-2-2V4a2 2 0 012-2z M8 7h8 M8 12h.1 M12 12h.1 M16 12h.1 M8 17h.1 M12 17h.1 M16 17h.1',
  close:'M6 6l12 12 M6 18L18 6', equal:'M5 9h14 M5 15h14',
  layers:'M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5',
  clock:'M22 12a10 10 0 11-20 0 10 10 0 0120 0 M12 6v6l4 2',
  file:'M6 2h8l5 5v15H5V2z M14 2v6h5 M9 12h6 M9 16h6'
}
const Icon = ({name,size=18})=>h('svg',{width:size,height:size,viewBox:'0 0 24 24',fill:'none',
  stroke:'currentColor','stroke-width':1.8,'stroke-linecap':'round','stroke-linejoin':'round','aria-hidden':true},
  [h('path',{d:paths[name]})])
Object.assign(paths,{
 home:'M3 3h7v9H3z M14 3h7v5h-7z M3 16h7v5H3z M14 12h7v9h-7z',
 pie:'M10 3a9 9 0 1 0 11 11H10z M14 2v8h8a9 9 0 0 0-8-8z',
 flow:'M3 7h17l-4-4 M21 17H4l4 4',
 shield:'M12 2 3.8 5v6.5C4 16 7.8 20 12 22c4.2-2 8-6 8.2-10.5V5z M8 12l3 3 5-6',
 wallet:'M20 8V6a2 2 0 0 0-2-2H5a3 3 0 0 0-3 3v10a3 3 0 0 0 3 3h15a1 1 0 0 0 1-1V9a1 1 0 0 0-1-1H5a2 2 0 0 1-2-2 M21 12h-5a2 2 0 0 0 0 4h5',
 arrow:'M4 12h16m-6-6 6 6-6 6',down:'M6 9l6 6 6-6',search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6',
 menu:'M3 6h18 M3 12h18 M3 18h18',history:'M3 5v5h5 M3 10a9 9 0 1 1 1 7 M12 7v5l3 2',
 chart:'M3 3v18h18 M8 16v-4m5 4V8m5 8V5',bank:'M2 9l10-6 10 6H2z M5 12v6 M10 12v6 M14 12v6 M19 12v6 M3 21h18',
 risk:'M2 12h5l3-8 4 16 3-8h5',doc:'M8 6h9M8 11h9M8 16h5 M4 2h16v20H4z',
 archive:'M3 4h18v5H3zM5 9v11h14V9 M10 13h4',reset:'M4 4v6h6 M4 10a8 8 0 1 1 2 8',
 link:'M10 13a4 4 0 0 0 6 .3l4-4A4 4 0 1 0 14 3l-2 2 M14 11a4 4 0 0 0-6-.3l-4 4a4 4 0 1 0 6 6l2-2',
 flag:'M5 22V4c6-6 9 5 16 0v11c-6 5-10-6-16 0',
 spark:'M11 3c1 6 3 8 9 9-6 1-8 3-9 9-1-6-3-8-9-9 6-1 8-3 9-9z M19 2v5 M16.5 4.5h5',
 box:'M3 7l9-5 9 5v10l-9 5-9-5z M3 7l9 5 9-5M12 12v10'
})
