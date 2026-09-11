from contextlib import closing

class FeatureProcessing:
    def __init__(self, iterator_factory):
        self._iterator_factory = iterator_factory

    def __iter__(self):
        return self._iterator_factory()

    def to_pd(self):
        import pandas as pd
        return pd.DataFrame.from_records(list(self))


class Processing:
    def __init__(self, iterator_factory):
        self._iterator_factory = iterator_factory

    def __iter__(self):
        return self._iterator_factory()

    def feature_extraction(self, topic, **kwargs):

        feature = topic(**kwargs)

        with closing(iter(self)) as messages:
            for message in messages: 
                feature.process(message)
        return feature.finalize()

