# Changelog

## 0.1.0

First release. Map Explorer moved out of CloudBench (kartoza/map-explorer#3).

- `MapExplorer` component: map view with layer search, legend and feature popups, and a catalogue page.
- Data comes from a `DataSource` the host passes in. Optional methods (`editStyle`, `downloadUrl`, `getExtraCatalogueSections`) turn the matching controls on.
- `createMemoryDataSource` for tests, `mapExplorerTheme` for hosts without a Chakra theme.
