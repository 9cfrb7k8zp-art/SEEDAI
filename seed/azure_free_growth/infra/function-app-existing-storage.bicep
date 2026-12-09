@description('Function App name.')
param functionAppName string

@description('Consumption plan name.')
param functionPlanName string

@description('Existing Storage account required by the Functions host. This module does not create Storage.')
param storageAccountName string

@description('Resource group containing the existing Storage account.')
param storageResourceGroupName string = resourceGroup().name

@description('Existing Cosmos DB account.')
param cosmosAccountName string

param location string = resourceGroup().location
param tags object = {
  project: 'SEED'
  architecture: 'free-growth'
  managedBy: 'Azure-Bicep'
}

resource storageAccount 'Microsoft.Storage/storageAccounts@2023-05-01' existing = {
  name: storageAccountName
  scope: resourceGroup(storageResourceGroupName)
}

resource cosmosAccount 'Microsoft.DocumentDB/databaseAccounts@2024-05-15' existing = {
  name: cosmosAccountName
}

var storageKey = listKeys(storageAccount.id, '2023-05-01').keys[0].value
var storageConnectionString = concat(
  'DefaultEndpointsProtocol=https;AccountName=',
  storageAccount.name,
  ';AccountKey=',
  storageKey,
  ';EndpointSuffix=',
  environment().suffixes.storage
)

resource functionPlan 'Microsoft.Web/serverfarms@2024-04-01' = {
  name: functionPlanName
  location: location
  kind: 'functionapp'
  sku: {
    name: 'Y1'
    tier: 'Dynamic'
  }
  properties: {
    reserved: true
  }
  tags: tags
}

resource functionApp 'Microsoft.Web/sites@2024-04-01' = {
  name: functionAppName
  location: location
  kind: 'functionapp,linux'
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    serverFarmId: functionPlan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'Python|3.11'
      appSettings: [
        {
          name: 'AzureWebJobsStorage'
          value: storageConnectionString
        }
        {
          name: 'FUNCTIONS_EXTENSION_VERSION'
          value: '~4'
        }
        {
          name: 'FUNCTIONS_WORKER_RUNTIME'
          value: 'python'
        }
        {
          name: 'WEBSITE_RUN_FROM_PACKAGE'
          value: '1'
        }
        {
          name: 'COSMOS_ENDPOINT'
          value: cosmosAccount.properties.documentEndpoint
        }
        {
          name: 'COSMOS_DATABASE'
          value: 'seed_ops'
        }
        {
          name: 'COSMOS_EVENTS_CONTAINER'
          value: 'growth_events'
        }
        {
          name: 'COSMOS_LESSONS_CONTAINER'
          value: 'learning_candidates'
        }
      ]
    }
  }
  tags: tags
}

resource cosmosDataRole 'Microsoft.DocumentDB/databaseAccounts/sqlRoleAssignments@2024-05-15' = {
  parent: cosmosAccount
  name: guid(functionApp.id, 'seed-function-cosmos-data-contributor')
  properties: {
    roleDefinitionId: concat(cosmosAccount.id, '/sqlRoleDefinitions/00000000-0000-0000-0000-000000000002')
    principalId: functionApp.identity.principalId
    scope: concat(cosmosAccount.id, '/dbs/seed_ops')
  }
}

output functionAppName string = functionApp.name
output functionPrincipalId string = functionApp.identity.principalId
