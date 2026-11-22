# supplifo
This project aims to clear up medical misinformation found online, especially those targetting young adults. The key purpose of this project is to utilise AI to educate, not provide medical advice.

See the [data README](data/README.md) for dataset sources and instructions for rebuilding them.


## Challenges and How they were solved

### Responses
The first challenge was to get the response to be under a SMOG score of 8. So we added additional instructions to for the model, as well as example documentation of what a year 8 reading level response was. This worked, however, its responses became less accurate and less safe, so now we have the problem of accuracy and safety.

The next challenge was to create responses that were entirely accurate and completely safe. Just adding more instructions overloaded the model, making its responses a tiny bit more accurate and safe, however the SMOG score averaged 11-12. Furthermore, there were still some failures with evidence after manual review.

The final challenge was for the RAG pipeline to generate responses that were of a year 8 reading level and were accurate, safe and trustworthy (response matches evidence). [Shin reponse here]

### App design
