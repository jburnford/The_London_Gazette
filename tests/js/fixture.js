import { decodeRecords } from "../../docs/js/data.js";

export function makeData() {
  return decodeRecords({
    version: 1,
    codes: {
      subtype: ["imperial", "foreign_consular"],
      kind: ["appoint", "approve"],
      basis: ["dateline", "published"],
      link: ["linked", "possible", "unlinked"],
    },
    id: ["a#0", "b#0", "c#0", "d#0"],
    date: ["1850-03-04", "1850-06-01", "1861-05-01", "1900-01-02"],
    year: [1850, 1850, 1861, 1900],
    basis: [0, 1, 0, 0],
    subtype: [0, 1, 0, 0],
    kind: [0, 1, 0, 0],
    terr: [0, -1, 0, 1],
    terr_printed: ["Jamaica", "Liverpool", "Jamaica", "Ceylon"],
    name: ["John Smith", "Señor Don Pedro Ruiz", "George Colley", "Anne Brown"],
    office: ["Governor", "Consul of Spain", "High Commissioner", "Colonial Secretary"],
    link: [0, -1, 1, 2],
  });
}

export const territories = [
  { label: "Jamaica", qid: "Q766", lat: 18, lon: -77 },
  { label: "Ceylon", qid: "Q854", lat: 7, lon: 80 },
];
