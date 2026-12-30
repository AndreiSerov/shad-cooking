+++
id = "demidovich-535"
source = "demidovich"
number = 535
topics = ["calculus"]
subtopics = ["calculus.limits"]
difficulty = 2
key_idea = "Вынести старшую экспоненту из-под логарифма"
has_answer = true
has_solution = true
url = "https://bank-zadach.ru/student/collections/demidovich/task/535"
+++

## Условие

Найдите предел
$$\lim_{x\to+\infty}\frac{\ln(2+e^{3x})}{\ln(3+e^{2x})}.$$

## Ответ

$\dfrac32$

## Решение

$$\frac{3x+\ln(1+2e^{-3x})}{2x+\ln(1+3e^{-2x})}\to\frac32,$$ так как оба логарифма стремятся к нулю (делим числитель и знаменатель на $x$).
