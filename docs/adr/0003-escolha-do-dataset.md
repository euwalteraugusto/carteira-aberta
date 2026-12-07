# ADR-0003: Dataset do projeto - Olist

**Status:** aceito

## Contexto
Precisamos de um dataset público, com várias tabelas relacionadas (para exigir joins de verdade) e métricas de negócio claras (para a semantic layer).

## Decisão
Usar o **Brazilian E-Commerce Public Dataset by Olist** (Kaggle): ~100 mil pedidos de 2016 a 2018, em 9 tabelas: `orders`, `order_items`, `order_payments`, `order_reviews`, `customers`, `sellers`, `products`, `geolocation`, `product_category_name_translation`.

## Por que
- Relacional de verdade: pedido → itens → produto/vendedor/cliente/pagamento/avaliação.
- Métricas naturais para o catálogo: receita, ticket médio, frete, atraso de entrega, nota média de avaliação, taxa de cancelamento.
- Dado anonimizado e público, então seguro para enviar traces ao Langfuse Cloud (ADR-0002).
- Nenhuma relação com outros projetos pessoais, o que mantém este repositório autônomo.

## Cuidados
- A licença é Creative Commons com restrição não comercial (CC BY-NC-SA 4.0). Confirmar na página do dataset antes de publicar.
- **Não versionar os CSVs no repositório.** Um script `scripts/download_olist.py` baixa os dados (o Kaggle exige conta/token) e o `.gitignore` exclui `data/raw/`.

## Consequências
+ Dataset conhecido: quem ler o projeto reconhece o domínio rapidamente.
- Por ser muito usado, o dataset sozinho não diferencia o projeto. O diferencial é a camada de confiabilidade (semantic layer, critic, evals).
