export function splitText(text) {
  const parts=text.match(/[^。！？!?]+[。！？!?]*(?:[”」』’])?|[。！？!?]+/g)??[text];
  return parts.flatMap(part=>part.length<=70?[part]:(part.match(/[^，；、,;]+[，；、,;]*|[，；、,;]+/g)??[part]).flatMap(c=>c.length>70?(c.match(/[\s\S]{1,58}/gu)??[c]):[c]));
}
