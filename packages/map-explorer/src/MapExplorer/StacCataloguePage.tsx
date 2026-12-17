import { useEffect, useState } from 'react'
import {
  Box,
  VStack,
  HStack,
  SimpleGrid,
  Text,
  Spinner,
  Button,
  Badge,
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  Link as ChakraLink,
  Tooltip,
  Image,
  Center,
} from '@chakra-ui/react'
import { useDataSource } from '../dataSource'
import type {
  CatalogueConnection,
  CatalogueGroupEntry,
  CatalogueItem,
  CatalogueLayerEntry,
  CatalogueSection,
  MapTarget,
  ThumbnailTarget,
} from '../types'

export type { MapTarget }

// The GeoPackage being browsed: its layers, under a breadcrumb.
interface BrowsedGroup {
  connection: CatalogueConnection
  group: CatalogueGroupEntry
}

interface StacCataloguePageProps {
  onOpenOnMap: (targets: MapTarget[]) => void
  emptyCatalogueMessage?: string
}

const DEFAULT_EMPTY_MESSAGE = 'No datasets published yet.'

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  const units = ['KB', 'MB', 'GB', 'TB']
  let value = bytes / 1024
  let unitIndex = 0
  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024
    unitIndex++
  }
  return `${value.toFixed(1)} ${units[unitIndex]}`
}

function describe(parts: (string | null | undefined | false)[]): string {
  return parts.filter(Boolean).join(' · ')
}

function updatedLabel(updated: string | null | undefined): string | null {
  if (!updated) return null
  const date = new Date(updated)
  return Number.isNaN(date.getTime()) ? null : `Updated ${date.toLocaleDateString()}`
}

function layerTarget(connection: CatalogueConnection, layer: CatalogueLayerEntry): MapTarget {
  return {
    connectionId: connection.connectionId,
    bucketName: connection.bucket,
    key: layer.key,
    format: layer.format,
    name: layer.name,
  }
}

type Download = (connectionId: string, key: string) => (() => void) | undefined

function layerItem(connection: CatalogueConnection, layer: CatalogueLayerEntry, download: Download): CatalogueItem {
  const isVector = layer.format === 'pmtiles'
  return {
    id: `s3-${connection.connectionId}-${layer.key}`,
    title: layer.name,
    badge: isVector ? 'Vector' : layer.format === 'copc' ? 'Point cloud' : 'Raster',
    description: describe([layer.size != null && formatBytes(layer.size), updatedLabel(layer.updated)]),
    hasThumbnail: true,
    thumbnail: layer.thumbnailKey ? { connectionId: connection.connectionId, key: layer.thumbnailKey } : undefined,
    mapTargets: [layerTarget(connection, layer)],
    // Style editors work on vector styles only.
    styleTarget: isVector ? { connectionId: connection.connectionId, key: layer.key, name: layer.name } : undefined,
    downloadOnClick: download(connection.connectionId, layer.key),
  }
}

function groupItem(
  connection: CatalogueConnection,
  group: CatalogueGroupEntry,
  onBrowse: (browsed: BrowsedGroup) => void,
  download: Download
): CatalogueItem {
  return {
    id: `s3-${connection.connectionId}-group-${group.id}`,
    title: group.name,
    badge: 'GeoPackage',
    description: describe([
      `${group.itemCount} layer${group.itemCount === 1 ? '' : 's'}`,
      group.sourceName,
      updatedLabel(group.updated),
    ]),
    hasThumbnail: true,
    thumbnail: group.thumbnailKey ? { connectionId: connection.connectionId, key: group.thumbnailKey } : undefined,
    thumbnails: group.layers
      .filter((layer) => layer.thumbnailKey)
      .slice(0, 4)
      .map((layer) => ({ connectionId: connection.connectionId, key: layer.thumbnailKey! })),
    mapTargets: group.layers.map((layer) => layerTarget(connection, layer)),
    onBrowse: () => onBrowse({ connection, group }),
    // The original upload, kept as the layers' source asset.
    downloadOnClick: group.sourceKey ? download(connection.connectionId, group.sourceKey) : undefined,
  }
}

function connectionTitle(connection: CatalogueConnection): string {
  return `${connection.connectionName} / ${connection.bucket}`
}

function buildS3Sections(
  catalogue: CatalogueConnection[],
  onBrowse: (browsed: BrowsedGroup) => void,
  download: Download
): CatalogueSection[] {
  return catalogue.map((connection) => ({
    id: `s3-${connection.connectionId}`,
    title: connectionTitle(connection),
    items: connection.entries.map((entry) =>
      entry.kind === 'group' ? groupItem(connection, entry, onBrowse, download) : layerItem(connection, entry, download)
    ),
  }))
}

const THUMBNAIL_HEIGHT = '140px'

// The data source supplies a URL that works in an <img>, which can't send an auth header.
function CatalogueThumbnail({
  target,
  alt,
  height = THUMBNAIL_HEIGHT,
}: {
  target?: ThumbnailTarget
  alt: string
  height?: string
}) {
  const dataSource = useDataSource()
  const [url, setUrl] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    if (!target) return
    let cancelled = false
    dataSource
      .thumbnailUrl(target.connectionId, target.key)
      .then((resolved) => {
        if (!cancelled) setUrl(resolved)
      })
      .catch(() => {
        if (!cancelled) setFailed(true)
      })
    return () => {
      cancelled = true
    }
  }, [dataSource, target])

  if (!target || failed) {
    return (
      <Center h={height} bg="gray.50" borderRadius="sm">
        <Text fontSize="xs" color="gray.400">No preview</Text>
      </Center>
    )
  }
  if (!url) {
    return (
      <Center h={height} bg="gray.50" borderRadius="sm">
        <Spinner size="sm" color="gray.400" />
      </Center>
    )
  }
  return (
    <Image
      src={url}
      alt={alt}
      h={height}
      w="100%"
      objectFit="contain"
      bg="gray.50"
      borderRadius="sm"
      loading="lazy"
      onError={() => setFailed(true)}
    />
  )
}

// A GeoPackage's first few layers, in a grid of small previews.
function CatalogueThumbnailGrid({ targets, alt }: { targets: ThumbnailTarget[]; alt: string }) {
  return (
    <SimpleGrid columns={2} spacing={1} h={THUMBNAIL_HEIGHT}>
      {targets.map((target) => (
        <CatalogueThumbnail key={target.key} target={target} alt={alt} height="68px" />
      ))}
    </SimpleGrid>
  )
}

function CatalogueCard({ item, onOpenOnMap }: { item: CatalogueItem; onOpenOnMap: (targets: MapTarget[]) => void }) {
  const { editStyle, downloadUrl } = useDataSource()
  const mapTargets = item.mapTargets ?? []
  const openLabel = item.onBrowse ? 'Open all on map' : 'Open on map'
  return (
    <VStack align="stretch" spacing={2} p={3} borderWidth="1px" borderRadius="md" bg="white">
      {item.hasThumbnail &&
        (item.thumbnails && item.thumbnails.length > 1 ? (
          <CatalogueThumbnailGrid targets={item.thumbnails} alt={`${item.title} layer preview`} />
        ) : (
          <CatalogueThumbnail target={item.thumbnail} alt={`${item.title} preview`} />
        ))}
      <HStack justify="space-between" align="start">
        {item.onBrowse ? (
          // A GeoPackage's title opens its layers, like Browse.
          <ChakraLink fontWeight="semibold" noOfLines={2} onClick={item.onBrowse}>
            {item.title}
          </ChakraLink>
        ) : (
          <Text fontWeight="semibold" noOfLines={2}>{item.title}</Text>
        )}
        {item.badge && (
          <Badge colorScheme={item.badge === 'GeoPackage' ? 'purple' : 'gray'} flexShrink={0}>
            {item.badge}
          </Badge>
        )}
      </HStack>
      {item.description && (
        <Text fontSize="sm" color="gray.600" noOfLines={2}>{item.description}</Text>
      )}
      <HStack justify="space-between" pt={1}>
        <HStack spacing={2}>
          {mapTargets.length > 0 ? (
            <Button size="sm" variant="outline" colorScheme="accent" onClick={() => onOpenOnMap(mapTargets)}>
              {openLabel}
            </Button>
          ) : (
            <Tooltip label="Not yet viewable on the map">
              <Button size="sm" variant="outline" colorScheme="accent" isDisabled>
                {openLabel}
              </Button>
            </Tooltip>
          )}
          {item.onBrowse && (
            <Tooltip label="See its layers, each with its own preview and style">
              <Button size="sm" variant="ghost" onClick={item.onBrowse}>
                Browse
              </Button>
            </Tooltip>
          )}
        </HStack>
        <HStack spacing={3}>
          {item.styleTarget && editStyle && (
            <ChakraLink
              fontSize="sm"
              color="gray.500"
              onClick={() => {
                const target = item.styleTarget!
                editStyle(target.connectionId, target.key, target.name)
              }}
            >
              Edit style
            </ChakraLink>
          )}
          {item.downloadOnClick ? (
            <ChakraLink fontSize="sm" color="gray.500" onClick={item.downloadOnClick}>
              Download
            </ChakraLink>
          ) : item.downloadHref ? (
            <ChakraLink href={item.downloadHref} isExternal fontSize="sm" color="gray.500">
              Download
            </ChakraLink>
          ) : downloadUrl ? (
            // This host offers downloads, just not for this item (a group with no source file).
            <Text fontSize="sm" color="gray.300">Download</Text>
          ) : null}
        </HStack>
      </HStack>
    </VStack>
  )
}

function CatalogueGrid({ items, onOpenOnMap }: { items: CatalogueItem[]; onOpenOnMap: (targets: MapTarget[]) => void }) {
  return (
    <SimpleGrid columns={{ base: 1, md: 2, lg: 3 }} spacing={4}>
      {items.map((item) => (
        <CatalogueCard key={item.id} item={item} onOpenOnMap={onOpenOnMap} />
      ))}
    </SimpleGrid>
  )
}

export default function StacCataloguePage({
  onOpenOnMap,
  emptyCatalogueMessage = DEFAULT_EMPTY_MESSAGE,
}: StacCataloguePageProps) {
  const dataSource = useDataSource()
  const [catalogue, setCatalogue] = useState<CatalogueConnection[]>([])
  const [extraSections, setExtraSections] = useState<CatalogueSection[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [browsed, setBrowsed] = useState<BrowsedGroup | null>(null)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setIsLoading(true)
      const [main, extra] = await Promise.all([
        dataSource.getCatalogue().catch(() => []),
        dataSource.getExtraCatalogueSections?.().catch(() => []) ?? [],
      ])
      if (cancelled) return
      setCatalogue(main)
      setExtraSections(extra)
      setIsLoading(false)
    }
    load()
    return () => {
      cancelled = true
    }
  }, [dataSource])

  const download: Download = (connectionId, key) =>
    dataSource.downloadUrl
      ? async () => {
          const url = await dataSource.downloadUrl!(connectionId, key)
          window.open(url, '_blank')
        }
      : undefined

  const sections = [...buildS3Sections(catalogue, setBrowsed, download), ...extraSections]

  return (
    <Box h="100%" overflowY="auto" p={6}>
      <VStack align="stretch" spacing={6} maxW="1100px" mx="auto">
        {browsed ? (
          <>
            <Breadcrumb fontSize="sm" color="gray.600">
              <BreadcrumbItem>
                <BreadcrumbLink onClick={() => setBrowsed(null)}>Catalogue</BreadcrumbLink>
              </BreadcrumbItem>
              <BreadcrumbItem>
                <BreadcrumbLink onClick={() => setBrowsed(null)}>{connectionTitle(browsed.connection)}</BreadcrumbLink>
              </BreadcrumbItem>
              <BreadcrumbItem isCurrentPage>
                <Text as="span">{browsed.group.name}</Text>
              </BreadcrumbItem>
            </Breadcrumb>
            <HStack justify="space-between" align="start">
              <Box>
                <HStack>
                  <Text fontSize="2xl" fontWeight="bold">{browsed.group.name}</Text>
                  <Badge colorScheme="purple">GeoPackage</Badge>
                </HStack>
                <Text color="gray.600" mt={1}>
                  {describe([
                    `${browsed.group.itemCount} layer${browsed.group.itemCount === 1 ? '' : 's'}`,
                    `from ${browsed.group.sourceName}`,
                  ])}
                </Text>
              </Box>
              <Button
                size="sm"
                colorScheme="accent"
                onClick={() => onOpenOnMap(browsed.group.layers.map((layer) => layerTarget(browsed.connection, layer)))}
              >
                Open all on map
              </Button>
            </HStack>
            <CatalogueGrid
              items={browsed.group.layers.map((layer) => layerItem(browsed.connection, layer, download))}
              onOpenOnMap={onOpenOnMap}
            />
          </>
        ) : (
          <>
            <Box>
              <Text fontSize="2xl" fontWeight="bold">Catalogue</Text>
              <Text color="gray.600" mt={1}>All datasets available to you.</Text>
            </Box>

            {isLoading && (
              <HStack justify="center" py={10}>
                <Spinner />
                <Text color="gray.600">Loading catalogue…</Text>
              </HStack>
            )}

            {!isLoading && sections.length === 0 && (
              <Text color="gray.500">{emptyCatalogueMessage}</Text>
            )}

            {!isLoading &&
              sections.map((section) => (
                <VStack key={section.id} align="stretch" spacing={3}>
                  <HStack>
                    <Text fontWeight="bold" fontSize="lg">{section.title}</Text>
                    <Text color="gray.500">
                      {section.items.length} dataset{section.items.length === 1 ? '' : 's'}
                    </Text>
                  </HStack>
                  <CatalogueGrid items={section.items} onOpenOnMap={onOpenOnMap} />
                </VStack>
              ))}
          </>
        )}
      </VStack>
    </Box>
  )
}
