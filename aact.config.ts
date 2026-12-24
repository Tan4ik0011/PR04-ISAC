import type { AactConfig } from "aact";
const config: AactConfig = {
  source: { type: "plantuml", path: "./docs/architecture/containers.puml" },
  rules: { acyclic: true, dbPerService: true, cohesion: true }
};
export default config;
