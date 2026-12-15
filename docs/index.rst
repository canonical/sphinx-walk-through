Sphinx walk-through
===================

``sphinx-walk-through`` is a Sphinx extension for interactive step-by-step code walk-throughs, that helps tell a story about what happens in the code.

As the reader moves through the steps, it displays commentary for each one, and shows the execution flow to the previous and next steps.


Example
-------

..  walk-through:: demo_sample.py

    ..  step:: initial_pair Starting values
        :start-at: INITIAL_PAIR =
        :end-at: INITIAL_PAIR =

        Defines the first two numbers of the Fibonacci sequence.

    ..  step:: fib_next Advancing the pair
        :symbol: next_pair
        :emphasize-lines: 3

        Computes the next pair by shifting ``b`` into ``a`` and summing ``a + b``.

    ..  step:: fib_sequence Building the sequence
        :symbol: fibonacci
        :emphasize-lines: 3

        Starts from :step:`initial_pair` and repeatedly calls :step:`fib_next` to collect ``n`` numbers.


..  toctree::
    :hidden:

    Home <self>
    installation-and-usage
    reference
    how-it-works
    developer-set-up
