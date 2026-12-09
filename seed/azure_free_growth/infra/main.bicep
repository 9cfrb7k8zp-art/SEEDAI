@description('Globally unique lowercase Cosmos DB account name. Free tier must be enabled on first creation.')
@minLength(3)
@maxLength(44)
param cosmosAccountName string

@description('Globally unique Azure Static Web App name.')
@minLength(2)
@maxLength(60)
param staticWebAppName string

@description('Azure Event Grid Basic topic name.')
@minLength(3)
@maxLength(50)
param eventGridTopicName string

@description('Azure Container Apps managed environment name.')
@minLength(2)
@maxLength(32)
param containerAppsEnvironmentName string

@description('Azure region. Use a region that supports all selected resource types.')
param location string = resourceGroup().location

param tags object = {
  project: 'SEED'
  architecture: 'free-growth'
  managedBy: 'Azure-Bicep'
}

var containerDefinitions = [
  {
    name: 'eden_registry'
    partitionKey: '/eden_id'
    ttl: -1
  }
  {
    name: 'model_registry'
    partitionKey: '/model_id'
    ttl: -1
  }
  {
    name: 'agent_registry'
    partitionKey: '/agent_id'
    ttl: -1
  }
  {
    name: 'container_registry'
    partitionKey: '/container_app_id'
    ttl: -1
  }
  {
    name: 'growth_events'
    partitionKey: '/model_id'
    ttl: 7776000
  }
  {
    name: 'learning_candidates'
    partitionKey: '/model_id'
    ttl: -1
  }
  {
    name: 'learning_approvals'
    partitionKey: '/model_id'
    ttl: -1
  }
  {
    name: 'resource_ledger'
    partitionKey: '/eden_id'
    ttl: -1
  }
  {
    name: 'capital_ledger'
    partitionKey: '/eden_id'
    ttl: -1
  }
  {
    name: 'pipeline_runs'
    partitionKey: '/pipeline_id'
    ttl: 7776000
  }
  {
    name: 'deployment_records'
    partitionKey: '/environment_id'
    ttl: 7776000
  }
  {
    name: 'event_archive'
    partitionKey: '/node_id'
    ttl: 7776000
  }
  {
    name: 'telemetry_archive'
    partitionKey: '/node_id'
    ttl: 2592000
  }
  {
    name: 'owner_inputs'
    partitionKey: '/owner_id'
    ttl: -1
  }
  {
    name: 'health_snapshots'
    partitionKey: '/node_id'
    ttl: 2592000
  }
]

resource cosmosAccount 'Microsoft.DocumentDB/databaseAccounts@2024-05-15' = {
  name: cosmosAccountName
  location: location
  kind: 'GlobalDocumentDB'
  properties: {
    databaseAccountOfferType: 'Standard'
    enableFreeTier: true
    consistencyPolicy: {
      defaultConsistencyLevel: 'Session'
    }
    locations: [
      {
        locationName: location
        failoverPriority: 0
        isZoneRedundant: false
      }
    ]
    publicNetworkAccess: 'Enabled'
    minimalTlsVersion: 'Tls12'
  }
  tags: tags
}

resource seedDatabase 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases@2024-05-15' = {
  parent: cosmosAccount
  name: 'seed_ops'
  properties: {
    resource: {
      id: 'seed_ops'
    }
    options: {
      throughput: 1000
    }
  }
}

resource seedContainers 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2024-05-15' = [for item in containerDefinitions: {
  parent: seedDatabase
  name: item.name
  properties: {
    resource: {
      id: item.name
      partitionKey: {
        paths: [
          item.partitionKey
        ]
        kind: 'Hash'
        version: 2
      }
      defaultTtl: item.ttl
      indexingPolicy: {
        indexingMode: 'consistent'
        automatic: true
        includedPaths: [
          {
            path: '/*'
          }
        ]
        excludedPaths: [
          {
            path: '/_etag/?'
          }
        ]
      }
    }
    options: {}
  }
}]

resource eventGridTopic 'Microsoft.EventGrid/topics@2022-06-15' = {
  name: eventGridTopicName
  location: location
  properties: {
    inputSchema: 'CloudEventSchemaV1_0'
    publicNetworkAccess: 'Enabled'
  }
  tags: tags
}

resource seedStaticWebApp 'Microsoft.Web/staticSites@2023-12-01' = {
  name: staticWebAppName
  location: 'eastus2'
  sku: {
    name: 'Free'
    tier: 'Free'
  }
  properties: {}
  tags: tags
}

resource containerAppsEnvironment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: containerAppsEnvironmentName
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'none'
    }
  }
  tags: tags
}

output cosmosEndpoint string = cosmosAccount.properties.documentEndpoint
output cosmosDatabaseName string = seedDatabase.name
output cosmosSharedThroughput int = 1000
output cosmosContainerCount int = length(containerDefinitions)
output eventGridTopicEndpoint string = eventGridTopic.properties.endpoint
output staticWebAppName string = seedStaticWebApp.name
output containerAppsEnvironmentId string = containerAppsEnvironment.id
