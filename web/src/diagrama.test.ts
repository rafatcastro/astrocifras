// node --test src/diagrama.test.ts (o Node roda TypeScript direto)
import assert from "node:assert/strict";
import { test } from "node:test";
import { diagrama } from "./diagrama.ts";

// casas da 6ª corda (Mi grave) para a 1ª (mi agudo); -1 = não toca
test("formas abertas da tabela", () => {
  assert.deepEqual(diagrama("C")!.casas, [-1, 3, 2, 0, 1, 0]);
  assert.deepEqual(diagrama("G")!.casas, [3, 2, 0, 0, 0, 3]);
  assert.deepEqual(diagrama("Am")!.casas, [-1, 0, 2, 2, 1, 0]);
  assert.deepEqual(diagrama("Em")!.casas, [0, 2, 2, 0, 0, 0]);
});

test("dedos das formas abertas", () => {
  assert.deepEqual(diagrama("C")!.dedos, [0, 3, 2, 0, 1, 0]);
  assert.deepEqual(diagrama("G")!.dedos, [2, 1, 0, 0, 0, 3]);
  assert.deepEqual(diagrama("D")!.dedos, [0, 0, 0, 1, 3, 2]);
});

test("pestana na forma de Mi: F", () => {
  const f = diagrama("F")!;
  assert.deepEqual(f.casas, [1, 3, 3, 2, 1, 1]);
  assert.deepEqual(f.pestana, { casa: 1, de: 0, ate: 5 });
  assert.deepEqual(f.dedos, [1, 3, 4, 2, 1, 1]);
});

test("pestana na forma de Lá: Bm", () => {
  const b = diagrama("Bm")!;
  assert.deepEqual(b.casas, [-1, 2, 4, 4, 3, 2]);
  assert.deepEqual(b.pestana, { casa: 2, de: 1, ate: 5 });
  assert.equal(b.primeiraCasa, 1);
});

test("acorde alto mostra a casa de início", () => {
  const d = diagrama("C#m")!; // forma de Lá na 4ª casa: x46654
  assert.deepEqual(d.casas, [-1, 4, 6, 6, 5, 4]);
  assert.equal(d.primeiraCasa, 4);
});

test("bemol, baixo e sem acorde", () => {
  assert.deepEqual(diagrama("Bb")!.casas, diagrama("A#")!.casas);
  assert.deepEqual(diagrama("A/C#")!.casas, diagrama("A")!.casas);
  assert.equal(diagrama("N"), null);
  assert.equal(diagrama("xyz"), null);
});

test("qualidade desconhecida cai na tríade", () => {
  assert.deepEqual(diagrama("D7M(9)")!.casas.length, 6);
});
