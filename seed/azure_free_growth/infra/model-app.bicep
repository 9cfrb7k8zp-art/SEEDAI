@description('Unique Container App name for this model adapter.')
param appName string

@description('Stable SEED model identifier.')
param modelId string

@description('Pinned public container image, preferably by digest.')
param image string

@secure()
@description('HMAC secret shared with the authenticated SEED server gateway. Supply from a secure pipeline variable; never store in source.')
param seedGatewayHmacSecret string

param location string
param environmentName string
param cosmosAccountName string
param cosmosDatabaseName string
param cosmosEndpoint string
param eventGridTopicName string
param eventGridTopicEndpoint string
param seedServerBaseUrl string
param tags object

resource environment 'Microsoft.App/managedEnvironments@2024-03-01' existing = {
  name: environmentName
}

resource cosmosAccount 'Microsoft.DocumentDB/databaseAccounts@2024-05-15' existing = {
  name: cosmosAccountName
}

resource eventGridTopic 'Microsoft.EventGrid/topics@2022-06-15' existing = {
  name: eventGridTopicName
}

resource modelApp 'Microsoft.App/containerApps@2024-03-01' = {
  name: appName
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    managedEnvironmentId: environment.id
    configuration: {
      activeRevisionsMode: 'Single'
      secrets: [
        {
          name: 'seed-gateway-hmac-secret'
          value: seedGatewayHmacSecret
        }
      ]
      ingress: {
        external: true
        targetPort: 8080
        transport: 'auto'
        allowInsecure: false
      }
    }
    template: {
      containers: [
        {
          name: 'seed-model-adapter'
          image: image
          resources: {
            cpu: json('0.25')
            memory: '0.5Gi'
          }
          env: [
            {
              name: 'SEED_MODEL_ID'
              value: modelId
            }
            {
              name: 'SEED_SERVER_BASE_URL'
              value: seedServerBaseUrl
            }
            {
              name: 'SEED_GATEWAY_HMAC_SECRET'
              secretRef: 'seed-gateway-hmac-secret'
            }
            {
              name: 'COSMOS_ENDPOINT'
              value: cosmosEndpoint
            }
            {
              name: 'COSMOS_DATABASE'
              value: cosmosDatabaseName
            }
            {
              name: 'EVENT_GRID_TOPIC_ENDPOINT'
              value: eventGridTopicEndpoint
            }
          ]
        }
      ]
      scale: {
        minReplicas: 0
        maxReplicas: 1
      }
    }
  }
  tags: union(tags, {
    seedModelId: modelId
    seedRole: 'model-adapter'
  })
}

resource cosmosDataRole 'Microsoft.DocumentDB/databaseAccounts/sqlRoleAssignments@2024-05-15' = {
  parent: cosmosAccount
  name: guid(modelApp.id, cosmosDatabaseName, 'seed-cosmos-data-contributor')
  properties: {
    roleDefinitionId: concat(cosmosAccount.id, '/sqlRoleDefinitions/00000000-0000-0000-0000-000000000002')
    principalId: modelApp.identity.principalId
    scope: concat(cosmosAccount.id, '/dbs/', cosmosDatabaseName)
  }
}

resource eventGridSenderRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(eventGridTopic.id, modelApp.id, 'seed-eventgrid-data-sender')
  scope: eventGridTopic
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'd5a91429-5739-47e2-a06b-3470a27159e7')
    principalId: modelApp.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

output appId string = modelApp.id
output appPrincipalId string = modelApp.identity.principalId
