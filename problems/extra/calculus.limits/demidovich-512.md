+++
id = "demidovich-512"
source = "demidovich"
number = 512
topics = ["calculus"]
subtopics = ["calculus.limits"]
difficulty = 1
key_idea = "Вид 1^бесконечность: выделить 1 + 3/(x^2-2)"
has_answer = true
has_solution = true
url = "https://bank-zadach.ru/student/collections/demidovich/task/512"
+++

## Условие

Найдите предел
$$\lim_{x\to\infty}\left(\frac{x^2+1}{x^2-2}\right)^{x^2}.$$

## Ответ

$e^3$

## Решение

$$\left(1+\frac{3}{x^2-2}\right)^{x^2}=\exp\left(x^2\ln\left(1+\frac3{x^2-2}\right)\right).$$ Показатель эквивалентен $\frac{3x^2}{x^2-2}\to3$, поэтому предел равен $e^3$.
