# References

## Primary sources

- Alistair Cockburn, "Hexagonal (Ports & Adapters) Architecture", HaT Technical Report 2005.02 (2005). The original article: intent, ports, adapters, primary and secondary sides, the weather-alert and discount examples, related patterns. https://alistair.cockburn.us/hexagonal-architecture/
- Alistair Cockburn and Juan Manuel Garrido de Paz, _Hexagonal Architecture Explained: How the Ports & Adapters Architecture Simplifies Your Life, and How to Implement It_ (2024; updated edition 2025). The book-length treatment by the pattern's author. Garrido de Paz died in April 2024, and Cockburn completed the book.
- Cockburn, code sample for the book (PDF). https://alistaircockburn.com/code%20hexarch%20book%20v0.9a.pdf
- Cockburn, talk slides, November 2025 (PDF). Uses the term "configurator" (aka composition root). https://alistaircockburn.com/Talk%202025-11%20Hexagonal.pdf
- Juan Manuel Garrido de Paz, "Ports and Adapters Pattern (Hexagonal Architecture)" (2018). The clearest conceptual walkthrough: actors, driver and driven ports, "For…ing" naming, dependency rules, misconceptions, and the four-stage test sequence. https://jmgarridopaz.github.io/content/hexagonalarchitecture.html

## Background cited by Cockburn

- Robert C. Martin, "The Dependency Inversion Principle" (1996). http://www.objectmentor.com/resources/articles/dip.pdf
- Martin Fowler, "Inversion of Control Containers and the Dependency Injection pattern" (2004). https://martinfowler.com/articles/injection.html
- Gamma, Helm, Johnson, Vlissides, _Design Patterns_ (1995), Adapter, pp. 139-150.
- Mock Objects. http://mockobjects.com
- Ward Cunningham, "Checks" pattern language (error handling at the boundary). http://c2.com/ppr/checks.html

## Further reading

- Wikipedia, "Hexagonal architecture (software)". https://en.wikipedia.org/wiki/Hexagonal_architecture_(software)
- AWS Prescriptive Guidance, "Building hexagonal architectures on AWS: best practices". https://docs.aws.amazon.com/prescriptive-guidance/latest/hexagonal-architectures/best-practices.html
- Albert Llousas, "Hexagonal Architecture: Common pitfalls". https://medium.com/@albert.llousas/hexagonal-architecture-common-pitfalls-f155e12388a3
- Jeffrey Palermo, "The Onion Architecture" (2008), and Robert C. Martin, "The Clean Architecture" (2012): later relatives that add prescriptions for the inside.

## Existing and legacy systems

- Michael Feathers, _Working Effectively with Legacy Code_ (2004). Characterization tests and dependency-breaking techniques used in the skill's [LEGACY.md](../../../skills/engineering/hexagonal-architecture/LEGACY.md).
- Martin Fowler, "Strangler Fig Application". https://martinfowler.com/bliki/StranglerFigApplication.html
