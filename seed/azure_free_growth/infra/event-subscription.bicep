@description('Existing Event Grid topic name.')
param eventGridTopicName string

@description('Existing Function App name. Deploy and publish function code before creating this subscription.')
param functionAppName string

resource eventGridTopic 'Microsoft.EventGrid/topics@2022-06-15' existing = {
  name: eventGridTopicName
}

resource functionApp 'Microsoft.Web/sites@2024-04-01' existing = {
  name: functionAppName
}

resource eventSubscription 'Microsoft.EventGrid/topics/eventSubscriptions@2022-06-15' = {
  parent: eventGridTopic
  name: 'seed-growth-ingest'
  properties: {
    destination: {
      endpointType: 'AzureFunction'
      properties: {
        resourceId: concat(functionApp.id, '/functions/seed_growth_ingest')
        maxEventsPerBatch: 1
        preferredBatchSizeInKilobytes: 64
      }
    }
    filter: {
      includedEventTypes: [
        'seed.learning.signal.v1'
        'seed.model.observation.v1'
        'seed.pipeline.validation.completed.v1'
        'seed.container.health.v1'
      ]
    }
    eventDeliverySchema: 'CloudEventSchemaV1_0'
  }
}

output eventSubscriptionName string = eventSubscription.name
