+++
id = "gen-int-x-3x"
source = "generated"
topics = ["calculus"]
subtopics = ["calculus.integrals", "calculus.limits"]
difficulty = 1
key_idea = "cos t близок к 1 на [x, 3x], интеграл от 1/t равен ln 3"
has_answer = true
has_solution = true
+++

## Условие

Найдите предел
$$\lim_{x\to 0+}\int_x^{3x}\frac{\cos t}{t}\,dt.$$

## Ответ

$\ln 3$

## Решение

$$\int_x^{3x}\frac{dt}{t}=\ln 3x-\ln x=\ln3.$$ При малых $x$ ошибка замены: $$0\le\int_x^{3x}\frac{1-\cos t}{t}\,dt\le(1-\cos3x)\ln3\to0.$$
