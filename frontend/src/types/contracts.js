/**
 * API contracts are validated server-side by Pydantic; these JSDoc types aid JS editors.
 * @typedef {'demo'|'live'} Mode
 * @typedef {'quick'|'deep'|'comprehensive'} Depth
 * @typedef {{id:string,title:string,location:string,text:string,kind:'web'|'pdf',provenance?:string,content_truncated?:boolean}} Source
 * @typedef {{stage:string,detail:string,at:string,plan?:object}} AgentEvent
 * @typedef {{id:string,mode:Mode,status:'draft'|'queued'|'running'|'completed'|'failed',topic:string,depth:Depth,events:AgentEvent[],documents:object[],chat:object[],result:object|null,saved:boolean}} ResearchSession
 */
export {};
