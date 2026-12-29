window.BahnbergeData = window.BahnbergeData || {};
// Alle Bahnhöfe. "db" sind Name und ID für die Fahrplanauskunft der Deutschen Bahn.
window.BahnbergeData.points = [
    {
      name: "München",
      coordinates: [48.140778, 11.554272],
      page: "muenchen.html",
      db: { name: "München Hbf", id: "8000261" }
    },
    {
      name: "Garmisch-Partenkirchen",
      coordinates: [47.4917, 11.0955],
      page: "garmisch.html",
      db: { name: "Garmisch-Partenkirchen", id: "8002187" }
    },
    {
      name: "Oberstdorf",
      coordinates: [47.4073, 10.2784],
      page: "oberstdorf.html",
      db: { name: "Oberstdorf", id: "8004585" }
    },
    {
      name: "Berchtesgaden",
      coordinates: [47.6314, 13.0013],
      page: "berchtesgaden.html",
      db: { name: "Berchtesgaden Hbf", id: "8000885" }
    },
    {
      name: "Tegernsee",
      coordinates: [47.7117, 11.7521],
      page: "tegernsee.html",
      db: { name: "Tegernsee", id: "8007632" }
    },
    {
      name: "Schliersee",
      coordinates: [47.7358, 11.8599],
      page: "schliersee.html",
      db: { name: "Schliersee", id: "8005367" }
    },
    {
      name: "Bayrischzell",
      coordinates: [47.6732, 12.0139],
      page: "bayrischzell.html",
      db: { name: "Bayrischzell", id: "8000834" }
    },
    {
      name: "Lenggries",
      coordinates: [47.6815, 11.5762],
      page: "lenggries.html",
      db: { name: "Lenggries", id: "8003643" }
    },
    {
      name: "Kochel am See",
      coordinates: [47.6594, 11.365],
      page: "kochel-am-see.html",
      db: { name: "Kochel", id: "8003355" }
    },
    {
      name: "Kufstein",
      coordinates: [47.5833, 12.169],
      page: "kufstein.html",
      db: { name: "Kufstein", id: "8100001" }
    },
    {
      name: "Aschau im Chiemgau",
      coordinates: [47.7761, 12.322],
      page: "aschau-im-chiemgau.html",
      db: { name: "Aschau(Chiemgau)", id: "8000621" }
    },
    {
      name: "Oberammergau",
      coordinates: [47.5981, 11.067],
      page: "oberammergau.html",
      db: { name: "Oberammergau", id: "8004503" }
    },
    {
      name: "Reutte in Tirol",
      coordinates: [47.4863, 10.719],
      page: "reutte-in-tirol.html"
    },
    {
      name: "Füssen",
      coordinates: [47.5696, 10.7],
      page: "fuessen.html",
      db: { name: "Füssen", id: "8002156" }
    },
    {
      name: "Mittenwald",
      coordinates: [47.4426, 11.261],
      page: "mittenwald.html",
      db: { name: "Mittenwald", id: "8004043" }
    },
    {
      name: "Ruhpolding",
      coordinates: [47.766, 12.65],
      page: "ruhpolding.html",
      db: { name: "Ruhpolding", id: "8005222" }
    }
  ];
// Bahnhöfe ohne eigene Seite und ohne Kartenmarker
window.BahnbergeData.otherStations = [
    { name: "Bad Kohlgrub", db: { name: "Bad Kohlgrub", id: "8000716" } },
    { name: "Bad Reichenhall", db: { name: "Bad Reichenhall", id: "8000737" } },
    { name: "Bad Tölz", db: { name: "Bad Tölz", id: "8000758" } },
    { name: "Benediktbeuern", db: { name: "Benediktbeuern", id: "8000869" } },
    { name: "Ehrwald-Zugspitzbahn", db: { name: "Ehrwald-Zugspitzbahn", id: "8100089" } },
    { name: "Eschenlohe", db: { name: "Eschenlohe", id: "8001880" } },
    { name: "Farchant", db: { name: "Farchant", id: "8001961" } },
    { name: "Fischbachau", db: { name: "Fischbachau", id: "8001992" } },
    { name: "Fischhausen-Neuhaus", db: { name: "Fischhausen-Neuhaus", id: "8001998" } },
    { name: "Gmund", db: { name: "Gmund(Tegernsee)", id: "8007631" } },
    { name: "Lähn", db: { name: "Lähn", id: "8100553" } },
    { name: "Oberau", db: { name: "Oberau", id: "8004506" } },
    { name: "Ohlstadt", db: { name: "Ohlstadt", id: "8004662" } },
    { name: "Salzburg Hbf", db: { name: "Salzburg Hbf", id: "8100002" } }
  ];
// Auswählbare Abfahrtsbahnhöfe in München
window.BahnbergeData.departureStations = {
    "Hauptbahnhof": { name: "München Hbf", id: "8000261" },
    "Ostbahnhof": { name: "München Ost", id: "8000262" },
    "Pasing": { name: "München-Pasing", id: "8004158" },
    "Donnersbergerbrücke": { name: "München Donnersbergerbrücke", id: "8004128" },
    "Harras": { name: "München Harras", id: "8004130" }
  };
